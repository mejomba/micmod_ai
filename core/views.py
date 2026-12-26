import datetime
import json
import time

import jdatetime
from django.conf import settings
from django.db.models import Avg, Value
from ajax_datatable import AjaxDatatableView
from ajax_datatable.app_settings import DISABLE_QUERYSET_OPTIMIZATION
from django.db.models import Q, CharField, TextField, IntegerField, FloatField, DecimalField
from django.apps import apps
from django.core.cache import cache
from django.contrib.auth import get_user_model
from django.contrib.auth.mixins import UserPassesTestMixin
from django.contrib.contenttypes.models import ContentType
from django.contrib.messages.views import SuccessMessageMixin
from django.core.exceptions import ImproperlyConfigured, PermissionDenied
from django.core.paginator import Paginator
from django.core.serializers.json import DjangoJSONEncoder
from django.db.models import Q
from django.db.models.functions import Coalesce
from django.http import HttpResponseRedirect, HttpResponse, JsonResponse, HttpResponseBadRequest, HttpResponseNotAllowed
from django.shortcuts import render, redirect
from django.template.loader import render_to_string
from django.urls import reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import ListView
from django.views.generic.detail import SingleObjectTemplateResponseMixin
from django.views.generic.edit import ProcessFormView, ModelFormMixin
from rest_framework.views import APIView

from _keenthemes import KTLayout
from accounts.extra_models import Profile
from accounts.mixins import FormFieldAccessMixin
from changelog.models import ChangeLog
from comments.forms import CommentsForm
from files.permissions import exclude_packing_comment_files, is_packing_comment_type
from micmod_base.models import Quotation
from order.models import Order
from payment.forms import GenericPaymentForm
from tools.import_data import import_customers_from_sepidar
from tools.utils import map_model_to_python_type, show_error, diff_time, build_column_filter, first_common_index
from workflow.forms import WorkFlowModelForm
from workflow.models import FlowAdminGroup
from workflow.views import FlowBaseView
from .allocation_access import (
    guard_generic_allocation_form, portal_allocation_model, proposal_model, protected_allocation_workflow,
)
from .forms import CustomBaseModelForm, WorkModelForm
from comments.models import Comments
from tools.form_tools import get_function

import openpyxl

from .models import ExtraData, PinUrl, Work

from .models import LogError
from services.payment_service import create_or_update_payment


class BaseView(UserPassesTestMixin,
               SingleObjectTemplateResponseMixin,
               SuccessMessageMixin,
               ModelFormMixin,
               ProcessFormView,
               FlowBaseView,
               FormFieldAccessMixin
               ):
    # has_flow = None
    priority_strategy = 'or'
    permission_strategy = 'or'
    allow_groups = []
    allow_perms = []
    custom_queries = []
    permission_priority_order = ['allow_perms', 'allow_groups']
    base_form = CustomBaseModelForm
    main_form = None
    formset_model = None
    formset = None
    formset_form = None
    formset_fk_field = None
    related_name_fk = ''
    workflow_form = WorkFlowModelForm
    detail_list = []
    create = None
    has_formset = None
    template_name = 'base_view.html'
    finish = None
    extra_formset = 1
    wf_access = None
    wf_access2 = None
    form_partial = []
    formset_partial = []
    _form_partial = []
    _formset_partial = []
    form_struct = None
    formset_l2 = None
    form = None
    submit_copy = None
    safe_methods = set()

    def __init__(self):
        super().__init__()
        self.extra_data = ExtraData()

    def dispatch(self, request, *args, **kwargs):
        view_name = self.request.GET.get('view_name', None)
        if view_name in self.__class__.safe_methods and hasattr(self, view_name):
            method = getattr(self, view_name)
            return method(request, *args, **kwargs)

        return super().dispatch(request, *args, **kwargs)

    def get_allow_perms(self):
        return None

    def test_func(self):
        if not self.model:
            raise ImproperlyConfigured(f'''BaseView need model attribute''')
        if not self.allow_perms:
            self.allow_perms = [f'{self.model._meta.app_label}.view_{self.model._meta.model_name}',
                                f'{self.model._meta.app_label}.add_{self.model._meta.model_name}',
                                f'{self.model._meta.app_label}.change_{self.model._meta.model_name}',
                                f'{self.model._meta.app_label}.delete_{self.model._meta.model_name}',
                                ]

        if self.priority_strategy == 'or':
            return any(self.__permission_priority_check(priority) for priority in self.permission_priority_order)
        if self.priority_strategy == 'and':
            return all(self.__permission_priority_check(priority) for priority in self.permission_priority_order)

    def __permission_priority_check(self, priority):
        permissions = getattr(self, priority)
        return self.__permission_check(permissions, priority)

    def __permission_check(self, permissions, priority):
        if 'perms' in priority and self.permission_strategy == 'or':
            return any(self.request.user.has_perm(perm) for perm in permissions)
        elif 'perms' in priority and self.permission_strategy == 'and':
            return all(self.request.user.has_perm(perm) for perm in permissions)

        if 'groups' in priority and self.permission_strategy == 'or':
            user_groups = self.request.user.groups.values_list('name', flat=True)
            for g in user_groups:
                if g in permissions:
                    return True

        elif 'groups' in priority and self.permission_strategy == 'and':
            user_groups = self.request.user.groups.values_list('name', flat=True)
            for g in user_groups:
                if g not in permissions:
                    return False

    def get_object(self, queryset=None):
        try:
            return super().get_object(queryset)
        except AttributeError as e:
            print('error ', __file__, e.__traceback__.tb_lineno, e)
            return None

    def get_formset_from_struct(self):
        try:
            return self.form_struct.get('childes')[0].get('form')
        except Exception as e:
            return None

    def get_form_from_struct(self):
        return self.form_struct.get('form')

    def get_form_class(self):
        if self.form_struct:
            self.form_class = self.form_struct.get('form')
        return self.form_class

    def auto_complete(self):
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

    def setup(self, request, *args, **kwargs):
        super().setup(request, *args, **kwargs)

        self.object = self.get_object()
        self.formset_form = self.get_formset_from_struct()

        if self.has_flow and not self.flow_config.get("append_last_step"):
            self.flow_config['flow_state_list'].append('مرحله نهایی')
            self.flow_config['flow_users_groups'].append(self.flow_config['flow_users_groups'][-1])
            self.flow_config['flow_form_constraint'].append([{"hide": [], "read": []}]) if self.__class__.__name__.lower() in settings.MULTI_GROUP_ACCESS_VIEW else self.flow_config['flow_form_constraint'].append({"hide": [], "read": []})
            self.flow_config['flow_formset_constraint'].append([{"hide": [], "read": []}]) #if self.__class__.__name__.lower() in settings.MULTI_GROUP_ACCESS_VIEW else self.flow_config['flow_formset_constraint'].append([{"hide": [], "read": []}])
            self.flow_config['flow_deadline'].append([0]) if self.__class__.__name__.lower() in settings.MULTI_GROUP_ACCESS_VIEW else self.flow_config['flow_deadline'].append(0)
            self.flow_config['append_last_step'] = True

            self.state_index = self.get_flow_index(self.object)

        # if request.method == 'GET':
        self.formset = self.get_formset_from_struct()

    def get(self, request, *args, **kwargs):
        if self.has_formset and not all([self.model, self.formset_model, self.formset_form]):
            raise ImproperlyConfigured(f'formset use but not configure [model, formset_model, formset_form] is required')
        if self.has_flow and not all([item for item in self.flow_config.keys()]):
            raise ImproperlyConfigured(f'''has_flow use but not configure [{super().flow_config.keys()}] is required''')
        if self.has_flow and not self.flow_config.get('flow_action'):
            raise ImproperlyConfigured(f'''has_flow use but not configure [flow_action] can't be None''')
        if self.has_flow and self.has_simple_flow:
            raise ImproperlyConfigured(f'''has_flow and has_simple_flow can't use together''')

        if self.has_flow and not self.flow_config.get("append_last_step"):
            self.flow_config['flow_state_list'].append('مرحله نهایی')
            self.flow_config['flow_users_groups'].append(self.flow_config['flow_users_groups'][-1])
            self.flow_config['flow_form_constraint'].append({"hide": [], "read": []})
            self.flow_config['flow_formset_constraint'].append([{"hide": [], "read": []}])
            self.flow_config['flow_deadline'].append(0)
            self.flow_config['append_last_step'] = True

        self.object = self.get_object()
        if self.has_flow:
            self.state_index = self.get_flow_index(self.object)

        if hasattr(self.form_class, 'form_state'):
            self.form_class.form_state = self.state_index

        if self.has_formset:
            self.formset_form.form_state = self.state_index
        return super().get(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        if 'duplicate' in self.request.POST:
            return super().post(request, *args, **kwargs)
        self.form_class = self.get_form_class()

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

        self.object = self.get_object()
        if self.has_flow:
            self.state_index = self.get_flow_index(self.object)

        self.get_form_kwargs()
        if self.has_flow:
            try:
                f = self.get_flow(self.object)
                flow_obj = f.order_by('id').last() if f else None
                if flow_obj and 'draft' in self.request.POST and flow_obj.wf_status == 1:
                    wfform = self.workflow_form(data=self.request.POST, initial=self.wf_initial,
                                                content_type_model=self.model, current_user=self.request.user,
                                                instance=flow_obj)
                else:
                    data = self.request.POST.copy()  # حالا mutable هست
                    data['to_user'] = self.wf_initial.get('to_user').pk
                    wfform = self.workflow_form(data=data, initial=self.wf_initial,
                                                content_type_model=self.model, current_user=self.request.user)
            except Exception as e:
                LogError.save_db(self.request, e, __file__)
                print('error ', __file__, e.__traceback__.tb_lineno, e)
                wfform = self.workflow_form(data=self.request.POST, initial=self.wf_initial,
                                            content_type_model=self.model, current_user=self.request.user)
        elif self.has_simple_flow:
            wfform = self.workflow_form(data=self.request.POST, initial=self.wf_initial,
                                        content_type_model=self.model, current_user=self.request.user)
        else:
            wfform = None
            self.form.wfform = wfform
            if self.form.is_valid():
                x = self.form_valid(self.form)
                if 'submit/copy' in self.request.POST:
                    self.form.instance.pk = None
                    s = super().get_context_data(form=self.form)
                    return self.render_to_response(s)
                else:
                    return x  # self.form_invalid(self.form)
            else:
                print(self.form.errors.as_data())
                return self.form_invalid(self.form)

        self.form.wfform = wfform
        self.formset = self.get_formset_from_struct()(self.request.POST, self.request.FILES,
                                                      instance=self.form.instance,
                                                      form_kwargs={
                                                          "constraint": {
                                                              "wf_access": True,
                                                              'form_state': self.state_index,
                                                              'request': self.request,
                                                              'form_constraint': self.flow_config.get(
                                                                  'flow_form_constraint'),
                                                              'formset_constraint': self.flow_config.get(
                                                                  'flow_formset_constraint')
                                                          }
                                                      }) if self.has_formset else None
        wf_form_valid = wfform.is_valid()
        if self.formset:
            if self.form.is_valid() and wf_form_valid and self.formset.is_valid():
                x = self.form_valid(self.form)
                if 'submit/copy' in self.request.POST:
                    self.form.instance.pk = None
                    return self.render_to_response(super().get_context_data(form=self.form))
                else:
                    return x
            else:
                return self.render_to_response(
                    self.get_context_data(form=self.form, workflow_form=wfform, formset=self.formset))
        elif self.form.is_valid() and wf_form_valid:
            x = self.form_valid(self.form)
            if 'submit/copy' in self.request.POST:
                self.form.instance.pk = None
                return self.render_to_response(super().get_context_data(form=self.form))
            else:
                return x
        else:
            self.formset = self.get_formset_from_struct()(self.request.POST, self.request.FILES, instance=self.form.instance,
                                                          form_kwargs={
                                                              "constraint": {
                                                                  "wf_access": True,
                                                                  'form_state': self.state_index,
                                                                  'request': self.request,
                                                                  'form_constraint': self.flow_config.get(
                                                                      'flow_form_constraint'),
                                                                  'formset_constraint': self.flow_config.get(
                                                                      'flow_formset_constraint')
                                                              }
                                                          }) if self.has_formset else None
            # return self.form_invalid(self.form)
            if self.formset:
                self.formset.is_valid()
            return self.render_to_response(self.get_context_data(form=self.form, workflow_form= wfform, formset=self.formset))
            # self.form_invalid(self.form)
        # if not self.form.is_valid():
        #     print(self.form.errors.as_data())
        #     return self.form_invalid(self.form)
        # if not wfform.is_valid():
        #     print(wfform.errors.as_data())
        #     return self.form_invalid(self.form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.request.user.is_superuser:
            context['submit_copy_text'] = 'ثبت و کپی'
        if self.request.user.base_group == 'trade':
            context['submit_copy_text'] = 'ثبت و کپی'
        elif self.request.user.base_group == 'sales':
            context['submit_copy_text'] = 'پیش فاکتور اول'
        workflow_form = kwargs.get('workflow_form')
        self.profile = Profile.get_or_create(self.request.user)
        context = KTLayout.init(context)
        context['has_flow'] = self.has_flow
        if self.has_flow:
            context['workflow_form'] = workflow_form or self.workflow_form(
                                                          content_type_model=self.model,
                                                          initial=self.wf_initial,
                                                          current_user=self.request.user,
                                                          )

            context['flow_state_index'] = self.state_index
            context['active_state'] = self.active_state
            context['flow_state_list'] = self.flow_config.get('flow_state_list')
            context['belong_to_group'] = self.wf_initial.get('belong_to_group')
            context['current_user_groups'] = self.request.user.groups.values_list('name', flat=True)
            context['wf_last_step_is_open'] = self.wf_last_step_is_open
            context['flow_admin'] = FlowAdminGroup.is_admin_of_group(self.request.user, self.flow_config.get('flow_users_groups')[self.state_index])
            if flow := self.get_flow(self.object):
                context['flow'] = flow.order_by('-id')

            try:
                context['finish'] = self.finish
            except Exception as e:
                context['finish'] = False
                print('firm error ', __file__, e.__traceback__.tb_lineno, e)

        if self.has_simple_flow:
            context['workflow_form'] = self.workflow_form(
                content_type_model=self.model,
                initial=self.wf_initial,
                current_user=self.request.user,
            )

        try:
            context['formset'] = self.formset(instance=self.object, form_kwargs={
                "constraint": {
                    "wf_access": self.wf_access,
                    'form_state': self.state_index,
                    'request': self.request,
                    'form_constraint': self.flow_config.get('flow_form_constraint'),
                    'formset_constraint': self.flow_config.get('flow_formset_constraint')
                }
            }) if self.formset else self.formset
        except:
            context['formset'] = self.formset

        context['allow_next'] = self.wf_access
        context['wf_access2'] = self.wf_access2
        context['allow_back'] = True  # برگشت همیشه مجاز است مگر در ویو نهایی بازنویسی شود
        context['allow_draft'] = True  # پیش نویس همیشه مجاز است مگر در ویو نهایی بازنویسی شود
        return context

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        # fields_access = self.field_access_by_user_permission()

        try:
            flow_user_groups = self.flow_config.get('flow_users_groups', [])
            try:
                self.state_index = self.get_flow_index(self.object) if self.state_index is None else self.state_index
                belong_to_groups = self.flow_config.get('flow_users_groups')[self.state_index] if self.has_flow else None
                belong_to_group = belong_to_groups[0] if isinstance(belong_to_groups, list) else belong_to_groups
            except Exception as e:
                belong_to_group = None
                print('firm error ', __file__, e.__traceback__.tb_lineno, e)

            """initial work flow form kwargs"""
            last_flow_objs = self.get_flow(self.object)

            from_user_ = None
            if self.state_index == 0 and not last_flow_objs:
                from_user_ = None
                print(__file__,'user none')

            elif self.state_index is not None and last_flow_objs.last().wf_status == 2:  # previous step is `back`
                from_user_ = last_flow_objs.last().to_user

            elif self.state_index is not None and last_flow_objs.last().wf_status == 3:  # previous step is `next`
                from_user_ = last_flow_objs.last().to_user

            elif self.state_index is not None and last_flow_objs.last().wf_status == 4:  # previous step is `change user`
                from_user_ = get_user_model().objects.filter(
                        id=last_flow_objs.last().to_user_id).first() if last_flow_objs else None

            elif self.state_index is not None and last_flow_objs.last().wf_status == 5:  # previous step is `first draft`
                from_user_ = last_flow_objs.last().from_user

            try:
                """work flow last step to_user should be to current user"""
                if flow_user_groups:
                    # if self.request.POST.get('draft'):
                    #     to_user = self.request.user
                    # if self.state_index == 0 and flow_user_groups[0] == flow_user_groups[1]:
                    #     to_user = self.request.user

                    wf_len = len(self.flow_config.get('flow_state_list'))

                    current_state_groups = flow_user_groups[self.state_index]
                    current_state_group = current_state_groups[0] if isinstance(current_state_groups, list) else [current_state_groups]

                    previous_state_groups = flow_user_groups[self.state_index - 1] if self.state_index > 0 else None
                    previous_state_group = previous_state_groups[0] if isinstance(previous_state_groups, list) else [previous_state_groups]

                    next_state_groups = flow_user_groups[self.state_index + 1] if self.state_index < wf_len - 1 else None
                    next_state_group = next_state_groups[0] if isinstance(next_state_groups, list) else [next_state_groups]

                    if current_state_group == next_state_group and current_state_group == previous_state_group:
                        to_user = last_flow_objs.last().to_user if last_flow_objs else self.request.user
                    elif current_state_group == next_state_group and previous_state_group is None:
                        to_user = self.request.user
                    elif self.state_index is not None and 'back' in self.request.POST:
                        to_user = self.get_flow_user(previous_state_group) if self.has_flow else None
                    elif self.state_index is not None and self.state_index + 1 == wf_len:
                        to_user = self.get_flow_user(current_state_group) if self.has_flow else None
                    elif self.state_index is not None:
                        if self.model.__name__.lower() == 'quotation':
                            to_user = self.request.user if self.has_flow else None
                        else:
                            to_user = self.get_flow_user(next_state_group) if self.has_flow else None

            except Exception as e:
                print('error: ', __file__, e.__traceback__.tb_lineno, e)
                to_user = None

            if self.has_flow:
                # fci = first_common_index(belong_to_groups, self.request.user.groups.values_list('name', flat=True))
                # self.wf_access2 = wf_access2 = fci

                # self.wf_access = wf_access = from_user_ == self.request.user or self.request.user.is_superuser or \
                #     FlowAdminGroup.is_admin_of_group(self.request.user, current_state_group, model=self.model) or \
                #     (bool(set(belong_to_groups) & set(self.request.user.groups.values_list('name', flat=True))) and
                #     (from_user_ == self.request.user or self.state_index == 0) and not last_flow_objs)

                self.wf_access = wf_access = from_user_ == self.request.user or self.request.user.is_superuser or \
                     FlowAdminGroup.is_admin_of_group(self.request.user, current_state_group, model=self.model) or \
                     (belong_to_group in self.request.user.groups.values_list('name',flat=True) and
                     (from_user_ == self.request.user or self.state_index == 0) and not last_flow_objs)

                fci = first_common_index(belong_to_groups, self.request.user.groups.values_list('name', flat=True))
                self.wf_access, self.wf_access2 = (self.wf_access, fci)
                # wf_access, wf_access2 = (wf_access, fci)

                # if self.object.cancel:
                #     self.wf_access = False

            try:
                deadline = datetime.timedelta(days=self.flow_config.get('flow_deadline')[self.state_index][0]) if isinstance(self.flow_config.get('flow_deadline')[self.state_index], list) else datetime.timedelta(days=self.flow_config.get('flow_deadline')[self.state_index])
            except Exception as e:
                deadline = datetime.timedelta(days=1)
                print(e)

            if self.has_flow:
                if flow := self.get_flow(self.object):
                    last_flow = flow.order_by('id').last()
                    self.finish = True if last_flow.wf_status == 3 and last_flow.state == self.flow_config.get('flow_state_list')[-2] else None
                if self.finish and not self.wf_last_step_is_open:
                    wf_access = self.wf_access = False
                self.wf_initial = {
                    'wf_access': self.wf_access,
                    'from_user': from_user_,
                    'to_user': to_user,
                    'state': self.flow_config.get('flow_state_list')[self.state_index] if self.has_flow else None,
                    'state_index': self.state_index,
                    'belong_to_group': belong_to_group,
                    'action': self.flow_config.get('flow_action'),
                    'deadline': datetime.datetime.now() + deadline if self.has_flow else None,
                    'flow_config': self.flow_config,
                    'create': False if self.object else True
                }
            elif self.has_simple_flow:
                self.wf_access = True
                self.wf_initial = {
                    'wf_access': self.wf_access,
                    'from_user': None,
                    'to_user': None,
                    'state': None,
                    'state_index': 0,
                    'belong_to_group': None,
                    'action': None,
                    'deadline': None,
                    'flow_config': {},
                    'create': False if self.object else True
                }

            """initial main form kwargs"""
            kwargs['initial'] = {
                "constraint": {
                    'form_state': self.state_index,
                    'request': self.request,
                    "wf_access": self.wf_access,
                    'form_constraint': self.flow_config.get('flow_form_constraint'),
                    'formset_constraint': self.flow_config.get('flow_formset_constraint'),
                    },
                # 'permission_access': fields_access,
                                 'wf_access': self.wf_access if self.has_flow else True,
                                 }
        except Exception as e:
            LogError.save_db(self.request, e, __file__)
            print('error: ', __name__, 'line',  e.__traceback__.tb_lineno, e)

            # self.wf_initial = {'create': self.create, 'flow_config': self.flow_config, }
            if self.has_flow:
                self.wf_initial = {
                        'wf_access': self.wf_access,
                        'from_user': from_user_,
                        'to_user': to_user,
                        'state': self.flow_config.get('flow_state_list')[self.state_index] if self.has_flow else None,
                        'state_index': self.state_index,
                        'belong_to_group': belong_to_group,
                        'action': self.flow_config.get('flow_action'),
                        'deadline': datetime.datetime.now() + deadline if self.has_flow else None,
                        'flow_config': self.flow_config,
                        'create': False if self.object else True
                    }
            kwargs['initial'] = {
                            "constraint": {
                                'form_state': self.state_index,
                                'request': self.request,
                                "wf_access": self.wf_access,
                                'form_constraint': self.flow_config.get('flow_form_constraint'),
                                'formset_constraint': self.flow_config.get('flow_formset_constraint'),
                                },
                                 'create': self.create
                                 }
        object_id = self.request.GET.get('object_id')
        ctt_id = self.request.GET.get('ctt_id')
        request_type = self.request.GET.get('request_type')
        if object_id and ctt_id and request_type:
            ctt = ContentType.objects.filter(pk=ctt_id)
            app_label = ctt.first().app_label
            model_name = ctt.first().model
            from django.apps import apps
            model = apps.get_model(app_label=app_label, model_name=model_name)
            if model._meta.label_lower == 'order.packingcomment':
                raise PermissionDenied('Use the dedicated Quick Packing portal.')
            x = model.objects.filter(pk=object_id).first()
            x.pk = None
            x.sku = None
            kwargs['instance'] = x

        return kwargs

    def form_valid(self, form):
        wf_obj = None
        if form.is_valid():
            """save main form"""
            # old_obj = self.model.objects.filter(Q(id=self.kwargs.get(f'{self.flow_model._meta.pk.name}')) | Q(id=self.kwargs.get('id'))).first()

            pk_field_nae = self.model._meta.pk.name
            old_obj = self.model.objects.filter(Q(**{pk_field_nae: self.kwargs.get('pk')}) | Q(**{pk_field_nae: self.kwargs.get('id')})).first()
            if 'uncanceled' in self.request.POST:
                old_obj.cancel = False
                old_obj.extra_data.request = self.request
                old_obj.save()
                # old_obj.save_comment(request=self.request)
                self.object.cancel = False
                self.object.extra_data.request = self.request
                self.object.save()
                return HttpResponseRedirect(self.get_success_url())
            if getattr(old_obj, 'cancel', None):
                if old_obj.cancel and isinstance(old_obj, Quotation):
                    return HttpResponseRedirect(reverse_lazy('micmod_base:quotations.view', kwargs={'pk': old_obj.pk}))
                if old_obj.cancel and isinstance(old_obj, Order):
                    pass
            if old_obj:
                old_obj.attach_image_file(old_obj)
                last_flow_obj = self.get_flow(old_obj)

                if self.has_flow and 'back' in self.request.POST:
                    wf_obj = form.wfform.save(commit=False)
                    wf_obj.from_user = self.request.user
                    wf_obj.object_id = old_obj.id
                    wf_obj.content_type = ContentType.objects.filter(app_label=old_obj._meta.app_label,
                                                                     model=old_obj._meta.model_name).first()

                    wf_obj.wf_status = 2  # back
                    wf_obj.extra_data.request = self.request
                    wf_obj.current_state_name = self.flow_config.get('flow_state_list')[self.state_index - 1]
                    wf_obj.save()
                    self.object.last_work_flow = wf_obj
                    self.object.extra_data.request = self.request
                    self.object.save()
                    return HttpResponseRedirect(self.get_success_url())
                    # return super().form_valid(form)

            if 'back' in self.request.POST:
                return super().form_valid(form)
            elif 'canceled' in self.request.POST:
                old_obj.cancel = True
                old_obj.save()
                # old_obj.save_comment(self.request, CommentsForm)
                old_obj.save_comment_(self.request)
                self.object.cancel = True
                self.object.extra_data.request = self.request
                self.object.save()
                return HttpResponseRedirect(self.get_success_url())
                # return super().form_valid(form)
            elif 'uncanceled' in self.request.POST:
                old_obj.cancel = False
                old_obj.save()
                # old_obj.save_comment(self.request, CommentsForm)
                old_obj.save_comment_(self.request)
                self.object.cancel = False
                self.object.extra_data.request = self.request
                self.object.save()
                return HttpResponseRedirect(self.get_success_url())
                # return super().form_valid(form)
            else:
                form.instance.extra_data.request = self.request
                new_obj = form.save(commit=True)

            # new_obj = form.save(commit=True) if 'back' in self.request.POST else None

            if new_obj:
                last_flow_obj = self.get_last_flow(new_obj)
                """save wf if user change"""
                if self.has_flow and 'change_user' in self.request.POST:
                    wf_obj = form.wfform.save(commit=False)
                    wf_obj.from_user = self.request.user
                    wf_obj.to_user = form.wfform.cleaned_data.get('to_current_group_user')
                    wf_obj.object_id = new_obj.id
                    wf_obj.content_type = ContentType.objects.filter(app_label=new_obj._meta.app_label,
                                                                     model=new_obj._meta.model_name).first()
                    wf_obj.wf_status = 4  # change user
                    wf_obj.extra_data.request = self.request
                    wf_obj.current_state_name = self.flow_config.get('flow_state_list')[self.state_index]
                    # wf_obj.save_user(self.request)
                    wf_obj.save()
                    new_obj.last_work_flow = wf_obj
                    new_obj.save()

                    print(__file__, '========= wf save as change user')
                    return HttpResponseRedirect(self.get_success_url())
                elif self.has_flow and ('next' in self.request.POST or 'submit' in self.request.POST or 'submit/copy' in self.request.POST or 'submit/copy_q' in self.request.POST):
                    """save workflow form (main)"""
                    if form.wfform.is_valid():
                        wf_obj = form.wfform.save(commit=False)
                        wf_obj.from_user = self.request.user
                        wf_obj.object_id = new_obj.id
                        wf_obj.content_type = ContentType.objects.filter(app_label=new_obj._meta.app_label,
                                                                         model=new_obj._meta.model_name).first()

                        wf_obj.wf_status = 3  # next
                        wf_obj.extra_data.request = self.request
                        wf_obj.current_state_name = self.flow_config.get('flow_state_list')[self.state_index + 1]  # Todo test for last step [index error]
                        wf_obj.save()
                        wf_obj.final_save()
                    else:
                        print(form.wfform.errors.as_data())
                elif self.has_flow and 'draft' in self.request.POST:
                    if 'to_user' in form.wfform.changed_data:
                        """ if to_user change save new flow object `save as change_user` """
                        wf_obj = form.wfform.save(commit=False)
                        wf_obj.from_user = self.request.user
                        wf_obj.object_id = new_obj.id
                        wf_obj.content_type = ContentType.objects.filter(app_label=new_obj._meta.app_label,
                                                                         model=new_obj._meta.model_name).first()
                        wf_obj.wf_status = 4  # change user
                        print('========= workflow save as change user')
                        wf_obj.extra_data.request = self.request
                        wf_obj.current_state_name = self.flow_config.get('flow_state_list')[self.state_index]
                        wf_obj.save()
                        # wf_obj.save_user(self.request)
                    elif not form.wfform.cleaned_data.get('from_user'):
                        """ if state 0 and from_user is None `save as first_draft` """
                        wf_obj = form.wfform.save(commit=False)
                        wf_obj.from_user = self.request.user
                        wf_obj.to_user = self.request.user
                        wf_obj.object_id = new_obj.id
                        wf_obj.content_type = ContentType.objects.filter(app_label=new_obj._meta.app_label,
                                                                         model=new_obj._meta.model_name).first()
                        wf_obj.wf_status = 5  # first draft
                        print('========= workflow save as first draft')
                        wf_obj.extra_data.request = self.request
                        wf_obj.current_state_name = self.flow_config.get('flow_state_list')[0]
                        wf_obj.save()
                        # wf_obj.save_user(self.request)
                try:
                    """save main form image and file"""
                    if form.image_model and form.image_groups:
                        new_obj.save_image(request=self.request,
                                           image_groups=form.image_groups,
                                           image_model=form.image_model,
                                           obj=new_obj,
                                           input_prefix='image',
                                           )
                    if form.file_model and form.file_groups:
                        new_obj.save_file(request=self.request,
                                          file_groups=form.file_groups,
                                          file_model=form.file_model,
                                          obj=new_obj,
                                          input_prefix='file'
                                          )
                    create_or_update_payment(self.request, new_obj)
                    # new_obj.save_payment(self.request)

                    """***NEW***"""
                    if form.has_comment:
                        new_obj.save_comment(self.request, CommentsForm)
                    """***NEW***"""

                    """***NEW***"""
                    if form.has_addition:
                        new_obj.save_additions(request=self.request)

                    """***NEW***"""

                except Exception as e:
                    # form.instance.errors = e
                    LogError.save_db(self.request, e, __file__)
                    print('error: ', e.__traceback__.tb_lineno, e)

                """save formset"""
                if self.has_formset and not (self.request.user.base_group == 'wh' and self.object.__class__.__name__ == 'Factor'):

                    old_details_ = getattr(new_obj, self.related_name_fk, None)
                    old_details = []
                    if old_details_:
                        old_details = list(old_details_.all())
                        old_details = [old_detail.attach_image_file(old_detail) for old_detail in old_details]

                    self.formset = self.get_formset_from_struct()(self.request.POST, self.request.FILES, instance=new_obj, form_kwargs={
                        "constraint": {
                            "wf_access": True,
                            'form_state': self.state_index,
                            'request': self.request,
                            'form_constraint': self.flow_config.get('flow_form_constraint'),
                            'formset_constraint': self.flow_config.get('flow_formset_constraint')
                        }
                    })
                    if self.formset.is_valid():
                        if hasattr(self.formset.forms[0], 'nested'):
                            fo = self.formset.save(request=self.request, related_name_fk=self.related_name_fk)
                        else:
                            for idx, f in enumerate(self.formset.forms):
                                pass
                                f.instance.extra_data.request = self.request
                                f.instance.extra_data.idx = idx
                            fo = self.formset.save()
                    else:
                        print(self.formset.errors)
                        fo = None

                    if fo:
                        for idx, fs_obj in enumerate(fo):
                            setattr(fs_obj, self.formset_fk_field, new_obj)

                    """save formset log"""
                    new_details = getattr(new_obj, self.related_name_fk, None)
                    if new_details:
                        new_details = list(new_details.all())

                    for idx, d in enumerate(new_details):
                        d.save_comment(self.request, CommentsForm)
                        if self.formset.form.image_model and self.formset.form.image_groups:
                            """save formset image and file"""
                            d.save_image(
                                request=self.request,
                                image_groups=self.formset.form.image_groups,
                                image_model=self.formset.form.image_model,
                                obj=d,
                                fk=self.related_name_fk,
                                form_idx=idx,
                            )
                        if self.formset.form.file_model and self.formset.form.file_groups:
                            d.save_file(
                                request=self.request,
                                file_groups=self.formset.form.file_groups,
                                file_model=self.formset.form.file_model,
                                obj=d,
                                fk=self.related_name_fk,
                                form_idx=idx,
                            )
                        create_or_update_payment(self.request, d)
                        # ToDo make dynamic

                """save main form log"""
                new_obj.attach_image_file(new_obj, form)
                print('form valid base view')

                if self.has_simple_flow:
                    wf_obj = form.wfform.save(commit=False)
                    wf_obj.from_user = self.request.user
                    wf_obj.object_id = new_obj.id
                    wf_obj.content_type = ContentType.objects.filter(app_label=new_obj._meta.app_label,
                                                                     model=new_obj._meta.model_name).first()
                    wf_obj.wf_status = 3  # next
                    print('========= workflow save as next')
                    wf_obj.extra_data.request = self.request
                    wf_obj.current_state_name = self.flow_config.get('flow_state_list')[self.state_index + 1]
                    wf_obj.save()
                    # wf_obj.save_user(self.request)
                # form.instance.pk = None
                try:
                    if wf_obj:
                        new_obj.last_work_flow = wf_obj
                    else:
                        new_obj.last_work_flow = last_flow_obj
                    new_obj.save()
                except Exception as e:
                    new_obj.last_work_flow = last_flow_obj
                    new_obj.save()
                    LogError.save_db(self.request, e, __file__)
                    show_error(e, __file__)
                return super().form_valid(form)
            return super().form_valid(form)
        return HttpResponseRedirect('.')


class Base:
    @classmethod
    def get_view_config(cls, file, view):
        import json
        with open(file, 'r', encoding='utf-8') as f:
            json_config: dict = json.load(f)
            return json_config.get(view)

    @staticmethod
    def get_flow_config(file, view):
        from translator import get_text as _
        res = {
            'flow_name': '',
            'flow_action': '',
            'flow_state_list': [],
            'flow_users_groups': [],
            'flow_deadline': [],
            'flow_form_constraint': [],
            'flow_formset_constraint': []
        }
        cfg: dict = Base.get_view_config(file, view)
        if view.lower() in settings.MULTI_GROUP_ACCESS_VIEW:
            if wf_config := cfg.get('workflow'):
                res['flow_name'] = _(wf_config.get('name'))
                res['flow_action'] = _(wf_config.get('action'))
                if config_list := wf_config.get('list'):
                    for config in config_list:
                        res['flow_state_list'].append(config.get('state'))
                        res['flow_users_groups'].append(config.get('groups'))
                        res['flow_deadline'].append(config.get('deadlines'))
                        res['flow_form_constraint'].append(config.get('form_constraints'))
                        res['flow_formset_constraint'].append(config.get('formset_constraints'))
        else:
            if wf_config := cfg.get('workflow'):
                res['flow_name'] = _(wf_config.get('name'))
                res['flow_action'] = _(wf_config.get('action'))
                if config_list := wf_config.get('list'):
                    for config in config_list:
                        res['flow_state_list'].append(config.get('state'))
                        res['flow_users_groups'].append(config.get('group'))
                        res['flow_deadline'].append(config.get('deadline'))
                        res['flow_form_constraint'].append(config.get('form_constraint'))
                        res['flow_formset_constraint'].append(config.get('formset_constraint'))

        return res


def download_excel(request, *args, **kwargs):
    print('get export excel')
    model_name = request.GET.get('model_name')
    app_name = request.GET.get('app_label')
    header = request.GET.get('header')

    from django.apps import apps
    model = apps.get_model(app_label=app_name, model_name=model_name)
    if proposal_model(model) or model._meta.label_lower == 'order.packingcomment':
        raise PermissionDenied('Use the dedicated Quick Packing portal.')

    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename="mydata.xlsx"'

    workbook = openpyxl.Workbook()
    worksheet = workbook.active
    worksheet.title = 'My Data'

    print(header)
    header = header.split(' ')
    print(header)
    for col_num, column_title in enumerate(header, 1):
        cell = worksheet.cell(row=1, column=col_num)
        cell.value = column_title

    queryset = exclude_packing_comment_files(model.objects.all()).values_list(*header)
    print(len(queryset))
    for row_num, row in enumerate(queryset, 1):
        for col_num, cell_value in enumerate(row, 1):
            cell = worksheet.cell(row=row_num + 1, column=col_num)
            cell.value = cell_value

    workbook.save(response)
    print(' download response')
    return response


class JsonTemplateResponseMixin:
    def dispatch(self, request, *args, **kwargs):
        if request.META.get('HTTP_X_REQUESTED_WITH') == 'XMLHttpRequest':
            print(request.GET)

        return super().dispatch(request, *args, **kwargs)


class CommentsFormView(View):

    def dispatch(self, request, *args, **kwargs):
        view_name = self.request.GET.get('view_name', None)
        if view_name:
            return self.__class__.get_view(view_name)(self, request, *args, **kwargs)
        return super().dispatch(request, *args, **kwargs)

    @classmethod
    def get_view(cls, view_name):
        return getattr(cls, view_name, 'get')

    def get(self, request, *args, **kwargs):
        from django.apps import apps
        from comments.models import CommentSeen
        app_label = kwargs.get("app_label")
        model_name = kwargs.get('model_name')
        ctt_id = kwargs.get('content_type')
        object_id = kwargs.get('object_id')

        try:
            app_label_rel = kwargs.get("app_label_rel")
            model_name_rel = kwargs.get('model_name_rel')
            ctt_id_rel = kwargs.get('content_type_rel')
            object_id_rel = kwargs.get('object_id_rel')
            model_rel = apps.get_model(app_label_rel, model_name_rel)
            obj_rel = model_rel.objects.filter(pk=object_id_rel).first()
            comments_rel = obj_rel.comments.all().order_by('-created_date')
        except Exception as e:
            app_label_rel = None
            model_name_rel = None
            ctt_id_rel = None
            object_id_rel = None
            model_rel = None
            comments_rel = []
            pass

        comment_type = self.request.GET.get('comment_type')
        model = apps.get_model(app_label, model_name)
        customer = sku = None
        if model.__name__.lower() == 'quotationitem':
            obj = model.objects.full_queryset(pk=object_id).first()
            customer = getattr(obj.quotation, 'customer_party_id', None)
            sku = getattr(obj, 'goods_code_fk', None)
        if model.__name__.lower() == 'factoritem':
            obj = model.objects.full_queryset(pk=object_id).first()
            try:
                customer = getattr(obj.qi.quotation, 'customer_party_id', None)
            except Exception as e:
                customer = getattr(obj.factor, 'customer_party_id', None)
            sku = getattr(obj.qi, 'goods_code_fk', None)
        else:
            obj = model.objects.filter(pk=object_id).first()
        if model.__name__.lower() == 'quotation':
            customer = getattr(obj, 'customer_party_id', None)
            sku = None
        if model.__name__.lower() == 'customer':
            customer = obj
            sku = None
        # if model.__name__.lower() == 'factor':
        #     customer = getattr(obj.q, 'customer_party_id', None)
        #     sku = None
        # if model.__name__.lower() == 'factoritem':
        #     customer = getattr(obj.qi.quotation, 'customer_party_id', None)
        #     sku = getattr(obj.qi, 'goods_code_fk', None)
        for_sku = Q(sku=sku) & Q(for_sku=True)
        for_customer = Q(customer=customer) & Q(for_customer=True)
        comments = Comments.objects.none()
        if comment_type == 'cancel':
            kwargs['submit_type'] = 'cancel'
            comments = obj.comments.all().order_by('-created_date')
        elif comment_type == 'comment':
            kwargs['submit_type'] = 'save_comment'
            comments = obj.comments.all().order_by('-created_date')
        elif comment_type == 'trade_inquiry':
            kwargs['submit_type'] = 'trade_inquiry'
            comments = obj.comments.all().order_by('-created_date')
        elif comment_type == 'order_error':
            kwargs['submit_type'] = 'order_error'
            comments = obj.comments.all().order_by('-created_date')
        elif comment_type == 'sales_cancel_order':
            kwargs['submit_type'] = 'sales_cancel_order'
            comments = obj.comments.all().order_by('-created_date')
        elif comment_type == 'factor_accounting':
            kwargs['submit_type'] = 'factor_accounting'
            comments = obj.comments.all().order_by('-created_date')
        comments |= Comments.objects.filter(Q(for_sku | for_customer), is_active=True)
        prefix = f'{app_label}__{model_name}__{ctt_id}__{object_id}'
        kwargs['comment_title'] = self.request.GET.get('comment_title', '')
        kwargs['comment_content'] = self.request.GET.get('comment_content', '')
        kwargs['customer'] = customer
        kwargs['sku'] = sku

        form = CommentsForm(prefix=prefix, initial=kwargs)
        if model.__name__.lower() == 'quotation' or model.__name__.lower() == 'factor':
            form.fields['for_sku'].widget.attrs['disabled'] = True
        image = None
        file = None
        if self.request.user.base_group != 'trade':
            comments = comments.filter(~Q(comment_title='Q'))
        for comment in comments:
            try:
                comment_seen, _ = CommentSeen.objects.get_or_create(comment=comment,
                                                                    creator_user=request.user,
                                                                    editor_user=request.user)
                image = comment.files.content_type.image_set
                file = comment.files.content_type.file_set
                comment_seen.extra_data.request = self.request
                comment_seen.save()
            except Exception:
                continue

        context = {'form': form,
                   'object_id': object_id,
                   'ctt_id': ctt_id,
                   'ctt_id_rel': ctt_id_rel,
                   'comments': comments,
                   'model_name_rel': model_name_rel,
                   'comments_rel': comments_rel,
                   'comment_type': comment_type,
                   'image': image,
                   'file': file,
                   'cancel_btn_text': 'uncanceled' if getattr(obj, 'cancel', None) else 'canceled',
                   'request': request}
        x = render_to_string('core/partial/form.html', context)

        return JsonResponse({'res': x})

    def get_comment_for_user(self, request, *args, **kwargs):
        pass


class PaymentFormView(View):
    def get(self, request, *args, **kwargs):
        from django.apps import apps
        from comments.models import CommentSeen
        app_label = kwargs.get("app_label")
        model_name = kwargs.get('model_name')
        ctt_id = kwargs.get('content_type')
        object_id = kwargs.get('object_id')
        model = apps.get_model(app_label, model_name)
        if model is Order:
            from order.order_list_access import can_view_order_payments
            if not request.user.is_authenticated or not can_view_order_payments(request.user):
                raise PermissionDenied('Order payment access denied.')
        obj = model.objects.filter(pk=object_id).first()
        # if model.__name__.lower() == 'quotationitem':
        #     obj = model.objects.full_queryset(pk=object_id).first()
        #     customer = getattr(obj.quotation, 'customer_party_id', None)
        #     sku = getattr(obj, 'goods_code_fk', None)
        # else:
        #     obj = model.objects.filter(pk=object_id).first()
        # if model.__name__.lower() == 'quotation':
        #     customer = getattr(obj, 'customer_party_id', None)
        #     sku = None

        payments = obj.payments.all().order_by('-created_date')
        prefix = f'{app_label}__{model_name}__{ctt_id}__{object_id}'
        kwargs['g_from_date'] = self.request.GET.get('g_from_date', '')
        kwargs['g_to_date'] = self.request.GET.get('g_to_date', '')
        kwargs['total_amount'] = self.request.GET.get('total_amount', '')
        kwargs['description'] = self.request.GET.get('description', '')


        form = GenericPaymentForm(prefix=prefix, initial=kwargs)
        file = None

        for payment in payments:
            try:
                file = payment.files.content_type.file_set
            except Exception:
                continue

        context = {'form': form,
                   'object_id': object_id,
                   'ctt_id': ctt_id,
                   'payments': payments,
                   'file': file,
                   'request': request}
        x = render_to_string('core/partial/generic_payment_form.html', context)

        return JsonResponse({'res': x})
############ new ##############hajinezhad###############

class BaseCustomView():
    def get_queryset_from_request(self):
        """
if request params is name__icontains=test&age=30 for example
this function  generate qry for load data from model db
qry = model.objects.filter(name__icontains=test, age=30 )
        """
        qry = dict()
        request_data = dict()
        for key, value in self.request_data.items():
            split_ = key.split('__')
            request_data[split_[0]] = (split_[1:], value)
        for field in self.model._meta.fields:
            value_ = request_data.get(field.name)
            if value_:
                value = value_[1]
                datatype = map_model_to_python_type(field)
                if datatype == 'int':
                    value = int(value)
                elif datatype == 'float':
                    value = float(value)
                qry[f'{"__".join([field.name]+ value_[0])}'] = value
        return qry

    def get_model(self, **kwargs):
        app_label = kwargs.pop('app_label', None)
        model_name = kwargs.pop('model_name', None)
        if app_label and model_name:
            self.model = apps.get_model(app_label=app_label.lower(), model_name=model_name.lower())
            if self.model._meta.label_lower == 'order.packingcomment':
                raise PermissionDenied('Use the dedicated Quick Packing portal.')
        return kwargs


class BaseCustomCreateView(BaseCustomView, ProcessFormView):
    template_name = ''

    def __init__(self):
        super().__init__()
        self.form = None
        self.context = None
        self.status = None
        self.instance = None

    def setup(self, request, *args, **kwargs):
        self.instance = None
        try:
            super().setup(request, *args, **kwargs)
            kwargs = self.get_model(**kwargs)
            if proposal_model(self.model) or (request.method == 'POST' and portal_allocation_model(self.model)):
                raise PermissionDenied('Use the dedicated portal form for allocation documents.')
            if pk := request.GET.get('pk'):
                self.instance = exclude_packing_comment_files(self.model.objects.filter(pk=pk)).first()
                if not self.instance:
                    self.status = 400
                    self.context = {'status': self.status}
                    return self.context
            else:
                self.instance = self.model()
            form_structures = json.loads(request.POST.get('form_structures','{}'))
            if not form_structures:
                form_structure_index = request.GET.get('form_structure_index')
                if form_structure_index:
                    self.instance.active_form_structure_index = form_structure_index
            else:
                self.instance.form_structures = form_structures
            self.form = self.instance.get_view_forms(request, *args, **kwargs)
            if request.method == 'POST':
                guard_generic_allocation_form(self.form)
            self.status = 200
            self.context = {'form': self.form, 'status': self.status}
            return self.context
        except PermissionDenied:
            raise
        except Exception as e:
            self.status = 500
            self.context = {'status': self.status, 'error': str(e)}
            return self.context
        finally:
            ...

    def get(self, request, *args, **kwargs):
        # return render(request, 'core/create/base.html', context)
        return self.context

    def post(self, request, *args, **kwargs):
        return self.context
        # return render(request, 'core/create/base.html', context)


class CustomCreateView(BaseCustomCreateView):

    def get(self, request, *args, **kwargs):
        super().get(request,*args,**kwargs)
        return render(request, 'core/create/base.html', self.context)

    def post(self, request, *args, **kwargs):
        super().post(request,*args,**kwargs)
        if self.form and self.form.is_valid():
            self.form.save()
            return redirect(f'{self.request.path_info}?pk={self.form.instance.pk}', )
        return render(request, 'core/create/base.html', self.context)


class CustomCreateViewAjax(BaseCustomCreateView):

    def __init__(self):
        super().__init__()
        self.data = None

    def setup(self, request, *args, **kwargs):
        super().setup(request, *args, **kwargs)
        # self.form.instance.get_workflow_forms()
        from django.forms import formset_factory
        from django.forms import inlineformset_factory
        from django.contrib.contenttypes.forms import BaseGenericInlineFormSet, generic_inlineformset_factory
        # workflow_fs = self.instance.WorkFlowForms()
        # ArticleFormSet = formset_factory(self.form.__class__, extra=2, max_num=1)
        # wfs = generic_inlineformset_factory(self.form._meta.model,form=self.form,)
        # d = ArticleFormSet()
        if self.form:
            self.data = self.form.serialized()

    def get(self, request, *args, **kwargs):
        super().get(request, *args, **kwargs)
        return JsonResponse({'data': self.data, 'status': self.status})

    def post(self, request, *args, **kwargs):
        super().post(request, *args, **kwargs)
        if self.form and self.form.is_valid():
            self.form.save()
        return JsonResponse({'data': self.data, 'status': self.status})


class BaseCustomListView(BaseCustomView,ListView):

    def __init__(self):
        super().__init__()
    def get_queryset(self):
        return super().get_queryset().filter(self.get_queryset_from_request())

    def setup(self, request, *args, **kwargs):
        super().setup(request, *args, **kwargs)
        self.get_model(**kwargs)
        self.request_data = self.request.GET or self.request.POST
        if not self.template_name:
            self.template_name = self.model.template_name_list or ''

    def get(self, request, *args, **kwargs):
        return super().get(self, request, *args, **kwargs)


def ajax_change_logs(request, *args, **kwargs):
    object_id = kwargs.get('object_id')
    app_name = kwargs.get('app_name')
    model_name = kwargs.get('model_name')
    from django.apps import apps
    x = apps.get_model(app_name, model_name)
    ctt = ContentType.objects.get_for_model(x).pk
    # ctt = ContentType.objects.filter(app_label=app_name, model=model_name)
    change_log = ChangeLog.objects.filter(object_id=object_id, content_type=ctt)
    context = {'logs': change_log}
    res = render_to_string(template_name='changelog/changelog.html', context=context)
    return JsonResponse({'res': res})


def delete_confirm(request, *args, **kwargs):
    app_label = request.GET.get('app_label')
    model_name = request.GET.get('model')
    object_id = request.GET.get('object_id')

    if app_label == 'order' and model_name == 'packingitem':
        model = apps.get_model(app_label, model_name)
        obj = model.objects.filter(pk=object_id).select_related('packing').first()
        if not obj or not obj.packing.user_has_workflow_access(request.user):
            return JsonResponse({"res": "workflow access denied"}, status=403)

    if app_label == 'order' and model_name in ('gio', 'gioitem'):
        from order.gio_sepidar import gio_is_locked
        obj = apps.get_model(app_label, model_name).objects.filter(pk=object_id).first()
        gio = (obj if model_name == 'gio' else obj.gio) if obj else None
        if not request.user.is_authenticated or not obj:
            return JsonResponse({"res": "GIO access denied"}, status=403)
        if gio_is_locked(gio):
            return JsonResponse({"res": "GIO is locked after Sepidar sending."}, status=409)

    template = 'core/partial/confirm_modal.html'
    context = {"main_message": "آیا از حذف این آیتم اطمینان دارید؟", "model": model_name,
               'object_id': object_id, 'app_label': app_label}
    res = render_to_string(template, context=context, request=request)
    return JsonResponse({"res": res})


def delete_ajax(request, *args, **kwargs):
    data = json.loads(request.body)
    app_label = data.get("app_label")
    model_name = data.get("model")
    object_id = data.get("object_id")
    from django.apps import apps
    model = apps.get_model(app_label, model_name)
    app_label, model_name = model._meta.app_label, model._meta.model_name
    if (app_label, model_name) == ('order', 'packingcomment'):
        raise PermissionDenied('Packing comment history is read-only.')
    obj = model.objects.filter(pk=object_id).first()
    if obj and (app_label, model_name) == ('files', 'file') and is_packing_comment_type(obj.content_type):
        raise PermissionDenied('Packing comment attachments are read-only.')

    if (app_label, model_name) == ('order', 'packingproposal'):
        return JsonResponse({"success": False, "error": "Use Quick Packing to cancel proposals."}, status=403)
    if ((app_label, model_name) == ('workflow', 'workflow') and obj
            and protected_allocation_workflow(obj.content_type)):
        return JsonResponse({"success": False, "error": "Workflow history is protected."}, status=403)

    if app_label == 'order' and model_name in ('packing', 'packingitem', 'gio', 'gioitem'):
        from order.allocation_deletions import delete_allocation_object
        return delete_allocation_object(request, model_name, obj)

    if obj:
        obj.extra_data.request = request
        obj.is_deleted = True
        obj.save()
        return JsonResponse({"success": True})
    return JsonResponse({"success": False})


class ImportCustomerFromSepidar(View):
    def get(self, request, *args, **kwargs):
        res = import_customers_from_sepidar(extra_data={"creator_user_id": 1, "editor_user_id": 1})
        dict_result = {'res': []}
        if isinstance(res, list):
            dict_result['res'] = res
        else:
            dict_result['res'].append(res or "مشتری جدیدی یافت نشد")
        rslt = render_to_string('core/import_customer_result.html', context=dict_result)
        return JsonResponse({'res': rslt}, safe=False)


class CustomAjaxDataTable(AjaxDatatableView):
    def _filter_queryset(self, column_names, search_value, qs, global_filtering, not_search_value=None):
        TEST_FILTERS = False
        search_filters = Q()
        for column_name in column_names:

            column_obj = self.column_obj(column_name)
            column_spec = self.column_spec_by_name(column_name)

            # v4.0.2: we now accept multiple search values (to be ORed)
            # Split search values;
            # example: 'aaa + bbb' -> ['aaa ', ' bbb']
            original_search_value = search_value
            if self.search_values_separator and self.search_values_separator in search_value:
                search_value = [t.strip() for t in search_value.split(self.search_values_separator)]
            if self.not_search_values_separator and self.not_search_values_separator in search_value:
                not_search_value = [t.strip() for t in search_value.split(self.not_search_values_separator)]

            if not_search_value:
                column_filter = build_column_filter(column_name, column_obj, column_spec, None, global_filtering, not_search_value)
            else:
                column_filter = build_column_filter(column_name, column_obj, column_spec, search_value, global_filtering)

            if column_filter:
                search_filters |= column_filter
                # if TEST_FILTERS:
                #     try:
                #         qstest = qs.filter(column_filter)
                #         trace('%8d/%8d records filtered over column "%s"' % (qstest.count(), qs.count(), column_name, ))
                #     except Exception as e:
                #         trace('ERROR filtering over column "%s": %s' % (column_name, str(e)))

        # if TEST_FILTERS:
        #     trace(search_filters)

        return qs.filter(search_filters)

    def get(self, request, *args, **kwargs):
        try:
            is_ajax_request = request.accepts("application/json")
        except AttributeError as e:
            # Django < 4.0
            is_ajax_request = request.is_ajax()

        if not is_ajax_request:
            return HttpResponseBadRequest()

        try:
            query_dict = request.REQUEST
            params = self.read_parameters(query_dict)
        except ValueError:
            return HttpResponseBadRequest()

        # Prepare the queryset and apply the search and order filters
        qs = self.get_initial_queryset(request)
        if not DISABLE_QUERYSET_OPTIMIZATION and not self.disable_queryset_optimization:
            if (
                    self.disable_queryset_optimization_select_related and
                    self.disable_queryset_optimization_only and self.disable_queryset_optimization_prefetch_related
            ):
                pass
            else:
                qs = self.optimize_queryset(qs)
        qs = self.prepare_queryset(params, qs)

        if params['length'] == -1:
            paginator = Paginator(qs, max(1, qs.count()))
        else:
            paginator = Paginator(qs, params['length'])
        response_dict = self.get_response_dict(request, paginator, params['draw'], params['start'])
        response_dict['footer_message'] = self.footer_message(qs, params)
        response_dict['toolbar_message'] = self.toolbar_message(qs, params)

        cost_averages = {
            'sea_avg': Avg(Coalesce('sea_extra_cost_percentage', Value(0.0))),
            'kala_avg': Avg(Coalesce('extra_cost_percentage', Value(0.0))),
            'air_avg': Avg(Coalesce('air_extra_cost_percentage', Value(0.0))),
            'express_avg': Avg(Coalesce('express_extra_cost_percentage', Value(0.0))),
        }
        if request.user.is_superuser or request.user.groups.filter(name__in=['CEO', 'total_admin']).exists():
            cost_averages['train_avg'] = Avg(Coalesce('train_extra_cost_percentage', Value(0.0)))
        response_dict['avg'] = qs.aggregate(**cost_averages)
        response_dict['count'] = qs.count()
        response_dict['pk_values'] = ','.join(map(str, qs.values_list('pk', flat=True)))

        # Prepare response
        response = HttpResponse(
            json.dumps(
                response_dict,
                cls=DjangoJSONEncoder
            ),
            content_type="application/json")

        return response


class Select2BaseSearch_(View):
    model = None
    title = None
    def get(self, request, *args, **kwargs):
        if self.model is None or self.title is None:
            raise ImproperlyConfigured('Select2BaseSearch "model" and "title" required')
        q = request.GET.get('q', None)
        obj = {}
        count = 0
        if q:
            qs = self.model.objects.filter(pk=q)
            obj['items'] = []
            for x in qs:
                item = {}
                item['id'] = x.pk
                item['text'] = getattr(x, self.title)
                obj['items'].append(item)
                count += 1
        obj['total_count'] = count
        return JsonResponse(obj, safe=False)


def getattr_recursive(obj, attr_list: list):
    if attr_list and obj:
        obj = getattr(obj, attr_list.pop(0))
        if attr_list and obj:
            return getattr_recursive(obj, attr_list)
        return obj


class Select2BaseSearch(View):
    model = None
    title = None
    # "core/select2/<str:app_name>/<str:model_name>/<str:title>/"

    def dispatch(self, request, *args, **kwargs):
        if kwargs.get('app_name', '').lower() == 'order' and kwargs.get('model_name', '').lower() in (
            'packingproposal', 'packingcomment',
        ):
            raise PermissionDenied('Use the dedicated Quick Packing portal.')
        view_name = self.request.GET.get('view_name', None)
        if kwargs.get('app_name', '').lower() == 'order' and kwargs.get('model_name', '').lower() in (
            'orderpayment', 'orderpaymentitem',
        ):
            from order.order_list_access import can_view_order_payments
            if not request.user.is_authenticated or not can_view_order_payments(request.user):
                raise PermissionDenied('Order payment access denied.')
        if view_name:
            return self.__class__.get_view(view_name)(self, request, *args, **kwargs)
        return super().dispatch(request, *args, **kwargs)

    @classmethod
    def get_view(cls, view_name):
        return getattr(cls, view_name, 'get')

    def packing_item_order_select2(self, request, app_name, model_name, title, *args, **kwargs):
        from order.gio_planning import scoped_orders
        from order.order_list_access import is_mac_price_viewer, order_price_text, order_price_values

        if (app_name, model_name, title) != ('order', 'order', 'item__part_number'):
            raise PermissionDenied('Invalid Packing order lookup.')
        q = request.GET.get('q', '')
        items = []
        if q.isdigit():
            orders = scoped_orders(request.user).filter(pk=q).select_related('item', 'currency')
            for order in orders:
                item = {'id': order.pk, 'text': getattr(order.item, 'part_number', '')}
                if is_mac_price_viewer(request.user):
                    item.update(order_price_values(order))
                    item['order_price_text'] = order_price_text(item)
                else:
                    # Preserve the legacy Packing form's price input for existing editors.
                    item['price'] = order.computed_price
                items.append(item)
        return JsonResponse({'items': items, 'total_count': len(items)})

    def get(self, request, app_name, model_name, title, *args, **kwargs):
        q = request.GET.get('q', None)
        obj = {}
        count = 0
        from django.apps import apps
        model = apps.get_model(app_name, model_name)
        title = title.split('__')
        if model is Order:
            from order.gio_planning import scoped_orders
            from order.order_list_access import can_view_order_prices, order_price_values

            if title != ['order_title']:
                raise PermissionDenied('Use the dedicated Order lookup.')
            items = []
            if q and q.isdigit():
                for order in scoped_orders(request.user).filter(pk=q).select_related('currency'):
                    item = {'id': order.pk, 'text': order.order_title}
                    if can_view_order_prices(request.user):
                        item.update(order_price_values(order))
                    items.append(item)
            return JsonResponse({'items': items, 'total_count': len(items)})
        if model._meta.app_label == 'order' and (len(title) > 1 or title[0] in ('price', 'computed_price', 'computed_amount')):
            from order.order_list_access import is_mac_price_viewer
            if is_mac_price_viewer(request.user):
                raise PermissionDenied('Use the dedicated Order lookup.')
        if q:
            qs = exclude_packing_comment_files(model.objects.filter(pk=q))
            obj['items'] = []
            for x in qs:
                item = {}
                item['id'] = x.pk
                item['text'] = getattr_recursive(x, title)
                # item['text'] = getattr(x, title)
                obj['items'].append(item)
                count += 1
        obj['total_count'] = count
        return JsonResponse(obj, safe=False)

    def order_in_paymnet_item(self, request, app_name, model_name, title, *args, **kwargs):
        from order.order_list_access import can_view_order_payments

        if (app_name, model_name, title) != ('order', 'order', 'order_title') or not (
            request.user.is_authenticated and can_view_order_payments(request.user)
        ):
            raise PermissionDenied('Order payment access denied.')
        q = request.GET.get('q', None)
        obj = {}
        count = 0
        from django.apps import apps
        model = apps.get_model(app_name, model_name)
        title = title.split('__')
        year = str(jdatetime.date.today().year - 1400).zfill(2)
        if q.isdigit():
            q = int(q)
            f = Q(pk=q) | Q(order_number=f'{year}-{q}')
        else:
            f = Q(order_number=q.upper())
        if q:
            qs = model.objects.filter(f)
            obj['items'] = []
            for x in qs:
                item = {}
                item['id'] = x.pk
                item['text'] = getattr_recursive(x, title)
                item['title'] = x.title,
                item['partnumber'] = x.item.part_number,
                item['total_price'] = x.total_price,
                item['total_paid'] = x.total_paid,
                item['remaining_amount'] = x.remaining_amount,
                item['quantity'] = x.final_quantity,
                item['remained_quantity'] = x.remaining_quantity,
                item['other_payments'] = x.where_is_other_payment
                item['currency_ref_id'] = x.currency.pk if x.currency else 0
                item['currency_ref_title'] = x.currency.title if x.currency else 'نا مشخص'
                obj['items'].append(item)
                count += 1
        obj['total_count'] = count
        return JsonResponse(obj, safe=False)

    def order_in_gio_item(self, request, app_name, model_name, title, *args, **kwargs):
        from order.gio_planning import scoped_orders
        from order.order_list_access import (
            can_view_order_payments, can_view_order_prices, is_mac_price_viewer, order_price_text, order_price_values,
        )

        if (app_name, model_name, title) != ('order', 'order', 'order_title'):
            raise PermissionDenied('Invalid GIO order lookup.')
        q = request.GET.get('q', None)
        obj = {}
        count = 0
        from django.apps import apps
        model = apps.get_model(app_name, model_name)
        if q:
            qs = self.smart_search(model, ['id', 'order_title'], q).filter(
                pk__in=scoped_orders(request.user).order_by().values('pk'),
                last_work_flow__current_state_name__icontains='gio',
            ).select_related('currency')
            show_prices = can_view_order_prices(request.user)
            show_payments = can_view_order_payments(request.user)
            mac = is_mac_price_viewer(request.user)
            obj['items'] = []
            for x in qs:
                item = {}
                item['id'] = x.pk
                item['text'] = x.order_title
                item['title'] = x.order_title or '-',
                item['quantity'] = x.final_quantity,
                if show_prices:
                    if mac:
                        item.update(order_price_values(x))
                        item['order_price_text'] = order_price_text(item)
                    item['total_price'] = round(x.total_price, 2),
                    item['currency_ref_title'] = x.currency.title if x.currency else 'نامشخص'
                if show_payments:
                    item['total_paid'] = round(x.total_paid, 2),
                    item['remaining_amount'] = round(x.remaining_amount, 2),
                    item['can_gio'] = item['total_price'] == item['total_paid']

                # item['remained_quantity'] = x.remaining_quantity,
                # item['other_payments'] = x.where_is_other_payment
                obj['items'].append(item)
                count += 1
        obj['total_count'] = count
        return JsonResponse(obj, safe=False)

    def smart_search(self, model, fields, text):
        q = Q()
        text = text.strip()

        for f in fields:
            field = model._meta.get_field(f)

            # فیلدهای متنی -> icontains
            if isinstance(field, (CharField, TextField)):
                q |= Q(**{f"{f}__icontains": text})

            # فیلدهای عددی -> exact یا تبدیل ورودی به عدد
            elif isinstance(field, (IntegerField, FloatField, DecimalField)):
                if text.isdigit():  # ورودی عددی است
                    q |= Q(**{f"{f}": text})

            # فیلدهای بولین
            elif field.get_internal_type() == "BooleanField":
                if text in ["true", "True", "1"]:
                    q |= Q(**{f"{f}": True})
                elif text in ["false", "False", "0"]:
                    q |= Q(**{f"{f}": False})

            # سایر فیلدها (تاریخ/زمان و...)
            # اگر بخوای میشه برای آنها هم rule اضافه کرد

        return model.objects.filter(q)


class GenericApiCall(View):

    def get(self, request, app_name, model_name, function, *args, **kwargs):
        from django.utils.module_loading import import_string

        model = import_string(f'{app_name}.api_call.{model_name}')
        GET = self.request.GET

        f = getattr(model, function, None)
        if f:
            res = f(**GET)

            template = self.get_template(GET.get('template_name'))
            if template:
                html = render_to_string(template, res)
                return JsonResponse({'res': html})
            else:
                return res

    def get_template(self, template_name):
        if template_name is None:
            return 'default_template.html'
        else:
            return f'core/partial/sepidar_api_call/{template_name}.html'


class DynamicViewRouter(View):
    valid_view = tuple()
    valid_for_get = tuple()

    def dispatch(self, request, *args, **kwargs):
        view_name = self.request.GET.get('view_name')
        if self.request.method != 'POST' and view_name not in self.valid_for_get:
            return HttpResponseNotAllowed(["POST"])

        if view_name and (view_name in self.valid_view or view_name in self.valid_for_get):
            return getattr(self, view_name)(request, *args, **kwargs)
        return super().dispatch(request, *args, **kwargs)


def get_user_pins(request, *args, **kwargs):

    user = request.user
    user_permission = user.get_all_permissions()
    user_perms = [p.split('.')[1] for p in user_permission]

    pinned_ids = set(PinUrl.objects.values_list('id', flat=True))

    # q = Q(permissions__codename__in=user_perms) | Q(permissions__isnull=True)
    pins = PinUrl.objects.filter(user=user, is_active=True).distinct()
    data = [{'pin_id': pin.id, 'pin_title': pin.title, 'pinned_ids': pin.id in pinned_ids} for pin in pins]
    return JsonResponse({'res': data}, safe=False)


def save_user_pins(request, *args, **kwargs):
    user = request.user
    pin_id = request.POST.get('pin_id')

    if not pin_id:
        return JsonResponse({'error': 'pin id is required'}, safe=False)

    pin = PinUrl.objects.get_or_create(user=user, id=pin_id)

    return JsonResponse({'status': 'ok', 'pin': {'pin_id': pin[0].id, 'pin_title': pin[0].title, 'pin_url': pin[0].url}}, safe=False)


def add_pin(request):
    if request.method == "POST":
        data = json.loads(request.body)

        title = data.get("title")
        url = data.get("url")
        user = request.user

        pin = PinUrl.objects.create(
            title=title,
            url=url,
            user=user,
            is_active=True
        )

        return JsonResponse({'status': 200, 'pin': {'pin_id': pin.id, 'pin_title': pin.title, 'pin_url': pin.url}}, safe=False)


def delete_pin(request):
    data = json.loads(request.body)
    pin_id = data.get("pin_id")

    PinUrl.objects.filter(
        id=pin_id,
        user=request.user
    ).update(is_active=False)

    return JsonResponse({"status": 200})


class WorkNotify(View):
    safe_methods = {'get', 'list', 'read_all_notif', 'read_one_notif', 'create_form', 'create_notif'}
    def dispatch(self, request, *args, **kwargs):
        view_name = self.request.GET.get('view_name', None)
        if view_name in self.__class__.safe_methods and hasattr(self, view_name):
            method = getattr(self, view_name)
            return method(request, *args, **kwargs)

        return super().dispatch(request, *args, **kwargs)

    def get(self, request, *args, **kwargs):
        pass

    def post(self, request, *args, **kwargs):
        pass

    def list(self, request, *args, **kwargs):
        user = self.request.user
        page = self.request.GET.get('page', 1)
        page_size = 20
        if user.is_authenticated:
            start = (page - 1) * page_size
            end = page * page_size
            out = list()
            notifs = Work.objects.filter(to_users=user, seen=False).order_by('seen', '-last_update_date')[start:end]
            for notif in notifs:
                temp = dict()
                temp['title'] = notif.title
                temp['body'] = notif.body
                temp['from_user'] = notif.from_user.username
                temp['address'] = notif.address
                temp['seen'] = notif.seen
                temp['pk'] = notif.pk

                out.append(temp)
            return JsonResponse({'res': out})


    def create_notif(self, request, *args, **kwargs):
        user = self.request.user
        data = json.loads(self.request.body)
        to_users = data.get('to_users')
        users = get_user_model().objects.filter(pk__in=to_users)
        if user.is_authenticated and data:
            d = {'from_user': user, 'title': data['title'], 'creator_user': user, 'editor_user': user,
                 'body': data['body'], 'address': data['address']}
            work_obj = Work.objects.create(**d)
            work_obj.to_users.set(users)
            return JsonResponse({'res': 'ok'}, status=200)
        return JsonResponse({'res': 'error'}, status=401)

    def create_form(self, request, *args, **kwargs):
        form = WorkModelForm(request=self.request)
        context = {'form': form}
        html = render_to_string('core/partial/work_form.html', context=context, request=self.request)
        return JsonResponse({'res': html})

    def read_all_notif(self, request, *args, **kwargs):
        user = self.request.user
        if user.is_authenticated:
            Work.objects.filter(to_users__in=[user]).update(seen=True)
            return JsonResponse({'res': 'ok'}, status=200)
        else:
            return JsonResponse({'res': 'لاگین منقضی شده است دوباره وارد شوید'}, status=401)

    def read_one_notif(self, request, *args, **kwargs):
        user = self.request.user
        pk = self.request.GET.get('pk', None)
        if user.is_authenticated and pk:
            Work.objects.filter(pk=pk).update(seen=True)
            return JsonResponse({'res': 'ok'}, status=200)
        else:
            return JsonResponse({'res': 'لاگین منقضی شده است دوباره وارد شوید'}, status=401)


from django.shortcuts import render
from django.http import JsonResponse
from .models import PageVisit, VisitCounter
from django.utils import timezone


def landing_page(request):
    import random
    time.sleep(1)

    # دریافت یا ایجاد شمارنده
    counter, created = VisitCounter.objects.get_or_create(id=1)

    # بررسی سشن برای جلوگیری از شمارش تکراری
    if request.method == 'GET':
        # کلید سشن برای تشخیص بازدید
        session_key = 'has_visited_landing'

        # اگر کاربر قبلاً بازدید نکرده باشد
        if not request.session.get(session_key, False):
            # افزایش شمارنده
            counter.total_visits += 1
            counter.save()

            # ذخیره جزئیات بازدید
            PageVisit.objects.create(
                ip_address=request.META.get('REMOTE_ADDR'),
                user_agent=request.META.get('HTTP_USER_AGENT', ''),
                session_id=request.session.session_key  # نیاز به اضافه کردن فیلد در مدل
            )

            # ثبت در سشن که بازدید انجام شده
            request.session[session_key] = True
            # تنظیم انقضای سشن (مثلاً 24 ساعت)
            request.session.set_expiry(86400)  # 24 ساعت به ثانیه

    # تعداد بازدیدهای منحصر‌به‌فرد (بر اساس سشن)
    unique_visits = PageVisit.objects.values('session_id').distinct().count()

    context = {
        'total_visits': counter.total_visits,
        'unique_visits': unique_visits,
    }
    tem = ['soon_fun.html']
    template = random.choice(tem)
    return render(request, template, context)


# API برای دریافت آمار به‌روز
def get_visit_stats(request):
    counter = VisitCounter.objects.get(id=1)
    return JsonResponse({
        'total_visits': counter.total_visits,
        'last_updated': counter.last_updated.strftime('%Y-%m-%d %H:%M:%S')
    })
