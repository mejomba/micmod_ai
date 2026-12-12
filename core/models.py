import importlib
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.forms import generic_inlineformset_factory
from django.core import serializers
from django.db import models
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey
import json

from django.db.models.functions import Coalesce
from django.forms import fields_for_model
from django.utils import timezone

from tools.utils import elapsed_time, to_jalali_date
from django.db.models import Q, Sum, Value, F, Count
from accounts.models import User
from workflow.models import WorkFlow, FlowAdminGroup

from translator import get_text as _
from django.contrib.contenttypes.fields import GenericRelation
from django.apps import apps
from django.conf import settings


from tools import utils
from django.db.models.query import QuerySet


class ExtraData(object):
    ...


class CHOICE:
    AIR = 'AIR'
    SEA = 'SEA'
    EXP = 'EXPRESS'

    supplier_country = (
        ("CHN", _("china")),
        ("HKG", _("hong-kong")),
        ("IRI", _("iran")),
    )

    trade_transportation_choice = (
        (AIR, _("air")),
        (SEA, _("sea")),
        (EXP, _("express")),
    )


class QuerysetManager(QuerySet):
    def update(self, **kwargs):
        super(QuerysetManager, self).update(**kwargs)


class BaseManager(models.Manager):
    # is_public = False
    def __init__(self, is_public=False):
        super().__init__()
        self.is_public = is_public

    def get_for_update(self):
        return QuerysetManager(self.model, using=self._db)

    def full_queryset(self, *args, **kwargs):
        qs = self._queryset_class(model=self.model, using=self._db, hints=self._hints)
        return qs.filter(*args, **kwargs)

    def get_query_set(self):
        ...

    def get_queryset(self):
        qs = super().get_queryset().filter(is_deleted=False)
        # qs = qs.extra(select={"work_flow_status": f"select max(id) from workflow_workflow where object_id=id and content_type_id={self.model.content_type().id} group by object_id,content_type_id"})
        if self.is_public:
            # print('================ public', self.model.objects)
            return qs.order_by('-last_update_date')
        else:
            user = get_user_model().objects.filter(pk=1)
            # return self.get_access_object(user)

            # print('================ private', self.model.objects)
        return qs.order_by('-last_update_date')

    def get_access_object(self, user, q="all", lst=True, groups_list=None, *args, **kwargs):
        from workflow.models import WorkFlow

        direct_access = ''
        user_groups_list = list(user.groups.values_list('name', flat=True))
        model_name = self.model.__name__
        if q == 'all' or q == 'pay' or q == 'sales_user' or q == 'delivery':
            direct_access = f'{model_name.lower()}_direct_access'
        if user.is_superuser or self.is_public or direct_access in user_groups_list or direct_access in user.user_permissions.values_list('name', flat=True):
            return self.model.objects.all()
        content_type = ContentType.objects.filter(model=self.model._meta.model_name,
                                                  app_label=self.model._meta.app_label).first()

        wfs = user.get_target_wf(groups_list=groups_list)
        object_id_from_flow = wfs.filter(content_type=content_type).values_list('object_id', flat=True)

        user_list = user.get_target_users(groups_list=groups_list)
        objects_from_user = self.model.objects.filter(
            Q(creator_user__in=user_list) |
            Q(editor_user__in=user_list)
        )
        objects_from_flow = self.model.objects.filter(pk__in=object_id_from_flow)

        qry = objects_from_user | objects_from_flow
        if q == 'active':
            quotations_record_lst = qry.filter(last_work_flow__to_user=user) #filter(lambda x: x.last_work_flow.to_user == user, qry)
            # for item in qry:
            #     wf = item.last_work_flow #WorkFlow.objects.filter(object_id=item.id, content_type=content_type).order_by('id').last()
            #     if wf and (wf.to_user == user):
            #         quotations_record_lst.append(item)
        elif q == 'not_over':
            # q = []
            # qry = qry.filter(last_work_flow__current_state_name='تایید کارشناس')
            # qry = qry.prefetch_related('quotation__qi')
            # for quotation in qry:
            #     quotation_item = quotation.quotation.all()
            #     for item in quotation_item:
            #         factor_item = item.qi.aggregate(total=Sum('quantity'))['total'] or 0
            #         if factor_item > 0:
            #             not_over = factor_item != item.quantity
            #             if not_over:
            #                 q.append(quotation)
            #                 break
            # return q
            quotations_record_lst = qry.filter(Q(last_work_flow__current_state_name='تایید کارشناس') | Q(last_work_flow__current_state_name='مرحله نهایی')).annotate(
                # FactorItem.quantity is FloatField; QuotationItem.quantity
                # is BigIntegerField. Keep the aggregate types explicit even
                # when the joined quantity is NULL and falls back to zero.
                factor_item_quantity=Coalesce(Sum('quotation__qi__quantity'), Value(0.0),
                                              output_field=models.FloatField()),
                qi_quantity=Coalesce(Sum('quotation__quantity'), Value(0),
                                     output_field=models.BigIntegerField()))\
                .filter(qi_quantity__gt=F('factor_item_quantity'))
        elif q == 'sales_admin_confirm':
            quotations_record_lst = qry.filter(sales_admin_confirm=False, cancel=False, is_deleted=False).filter(~Q(last_work_flow__current_state_name='پیش فاکتور اولیه') &
                                                                                 ~Q(last_work_flow__current_state_name='استعلام قیمت'))
        else:
            quotations_record_lst = qry

        if kwargs.get('quotation') and q == 'active':
            return quotations_record_lst.filter(sepidar_number__isnull=True, cancel=False)
        elif lst:
            return [x for x in quotations_record_lst if x]
        else:
            return quotations_record_lst

        return quotations_record_lst


class BaseModelAuto:
    __fields = None
    base_fields = []
    excluded_fields = []
    form_structures = []
    form_class = None
    safe_delete = True
    excluded_keys = list()
    template_name_list = ''
    WorkFlowForms = None
    extra_prefix = ''
    form_crispy = False
    form_label = 'on-border'
    css_class = 'row row-cols5'
    field_groups = []

    def get_workflow_forms(self):
        if not self.WorkFlowForms:
            from workflow.models import WorkFlow
            self.__class__.WorkFlowForms = generic_inlineformset_factory(WorkFlow, extra=1, can_delete=False)
        self.workflows_forms = self.WorkFlowForms(instance=self)
        return self.workflows_forms

    def __init__(self, *args, **kwargs):
        self.active_form_structure_index = 0
        self.serialized_ = None
        self.workflows_forms = None
        self.excluded_fields += ['created_date', 'last_update_date', 'is_deleted', 'creator_user', 'editor_user']

    @property
    def serialized(self):
        return json.loads(serializers.serialize('json', [self]))

    def get_base_fields(self):
        if self.base_fields:
            return self.base_fields
        else:
            self.base_fields = [field.name for field in self._meta.fields if field.editable and not field.primary_key]
            self.base_fields = list(set(self.base_fields)
                                    - set(self.excluded_fields)
                                    - {'creator_user', 'editor_user', 'group', 'is_deleted'}
                                    )
            self.base_fields.sort()
            return self.base_fields

    def get_fields(self, fields=None):
        if fields is None:
            fields = []
        if not self.__fields:
            self.__fields = fields_for_model(self.__class__, self.get_base_fields())
        result = dict()
        for field in fields:
            result[field] = self.__fields.get(field)
        return result

    def get_form(self, *args, **kwargs):
        return self.get_form_class()(model=self.__class__, fields=None, *args, **kwargs)

    def get_form_class(self, *args, **kwargs):
        if self.form_class:
            return self.form_class
        else:
            self.form_class = importlib.import_module(f'core.forms').CustomBaseModelFormAuto  # (model=cls, *args, **kwargs)
            return self.form_class

    def get_view_forms(self, request, *args, **kwargs):
        form_structure = self.get_form_structure(self.active_form_structure_index)
        if request.META['REQUEST_METHOD'] == 'POST':
            kwargs['data'] = request.POST
        else:
            data = request.GET
            for key, value in data.items():
                if getattr(self, key, 'NUN') != 'NUN':
                    setattr(self, key, value)
        kwargs['instance'] = self
        self.kwargs = kwargs
        self.args = args
        forms = self.__get_view_forms(form_structure, request, *args, **kwargs)
        if forms:
            return forms[0]

    def __get_view_forms(self, form_structure, request, *args, **kwargs):
        forms = list()
        method = request.META['REQUEST_METHOD']
        instance = kwargs.get("instance")
        prefix = kwargs.get("prefix")
        # get child forms based form_structure
        for item in form_structure:
            form = None
            extra_prefix = (item.get("form") or item.get("model") or '').replace('.', "_")
            relation_field = item.get("rel")
            kwargs['prefix'] = f"{prefix + '_' if prefix else ''}{extra_prefix}"
            # get form based form_structure
            if item.get("form"):
                app_label, form_name = item.get("form").split(".")
                form_module = importlib.import_module(f'{app_label}.forms')
                form = getattr(form_module, form_name, None)
                model = getattr(form, "._meta", None)
            elif item.get('model'):
                if instance and item.get("model") == "this":
                    model = instance._meta.model
                else:
                    app_label, model_name = item.get("model").split(".")
                    model_module = importlib.import_module(f'{app_label}.models')
                    model = getattr(model_module, model_name, None)
                if not instance:
                    instance = model()
                form = instance.get_form_class()
            form.form_structure = form_structure
            # update instance data of form
            if method == "GET" and getattr(form, "_meta", None):
                if relation_field:
                    form_instance = model.objects.filter(**{relation_field: instance}).first() or model()
                else:
                    form_instance = instance or model() if model else None
                if form_instance and item.get("clone"):
                    for key in item.get("clone"):
                        value = getattr(instance, key, None)
                        if value and getattr(form_instance, key, None):
                            setattr(form_instance, key, value)
                kwargs['instance'] = form_instance
                form = form(model=model, fields=item.get("fields"), *args, **kwargs)
                form.instance.pre_process_on_get_method()
            elif method == "POST":
                if relation_field:
                    kwargs['data']._mutable = True
                    kwargs['data'][f"{kwargs['prefix']}-{relation_field}"] = str(instance.pk)
                    kwargs['data']._mutable = False
                    kwargs['instance'] = model.objects.filter(**{relation_field: instance}).first()
                form = form(model=model, fields=item.get("fields"), *args, **kwargs)
                form.is_valid()
                form.instance.pre_process_on_post_method()
            form.instance.extra_data.request = request
            if relation_field:
                form.change_hidden([relation_field])
            if item.get("forms"):
                form.forms = self.__get_view_forms(item.get("forms"), request, *args, **kwargs)
            forms.append(form)

        return forms

    def pre_process_on_get_method(self, data=None):
        ...

    def pre_process_on_post_method(self, data=None):
        ...

    def get_form_structure(self, index=0):
        if self.form_structures:
            return self.form_structures[index]
        else:
            return [
                {"model": "this", "form": None,
                 "fields": {"enabled": ["__all__"], "disabled": [], "hidden": []},
                 "field_groups": [],
                 "forms": []}
            ]
    @staticmethod
    def get_model_config(app_label,  model_name, filter_str):
        queryset = []
        fields = []
        labels = []
        model = apps.get_model(app_label, model_name)
        for field in model._meta.get_fields():
            if hasattr(field, 'verbose_name'):
                fields.append(field.name)
                labels.append(field.verbose_name)
            else:
                fields.append(field.name)
                labels.append(field.name)
        config_json = {
            'fields': fields,
            'labels': labels
        }
        if filter_str:
            for filtr in filter_str:  # filter_str = [{'id':'4559'}, {'sku':'7589'}, ...]
                for k, v in filtr.items():
                    # x = getattr(self, k, None)
                    queryset = model.objects.filter(**{k: v})
        else:
            queryset = model.objects.all()

        return config_json
        # return queryset, config_json


class BaseFunctions():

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

        with open(file, 'r', encoding='utf-8') as f:
            json_config: dict = json.load(f)
            cfg = json_config.get(view)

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

    def log_error(self, e):
        print('error: ', e.__traceback__.tb_lineno, e, 's')

    def state(self, flow_config, state_index, request, obj):
        """
        اگر کاربر به جریان کاری دسترسی داشت دکمه های بعدی و قبلی محاسبه میشوند
        """
        last_flow_objs = obj.last_work_flow
        from_user_ = last_flow_objs.to_user
        current_state_group = flow_config.get('flow_users_groups')[state_index]
        belong_to_group = current_state_group
        user = request.user

        wf_access = from_user_ == user or user.is_superuser or \
                                 FlowAdminGroup.is_admin_of_group(user, current_state_group, model=obj.__class__) or \
                                 (belong_to_group in user.groups.values_list('name', flat=True) and (from_user_ == user or state_index == 0) and not last_flow_objs)

        # fci = first_common_index(belong_to_groups, self.request.user.groups.values_list('name', flat=True))
        # self.wf_access, self.wf_access2 = (self.wf_access, fci)

        back_state = next_state = None
        if wf_access:
            state_len_1 = len(flow_config.get('flow_state_list')) - 1
            if 0 < state_index < state_len_1:
                back_state = flow_config.get('flow_state_list')[state_index - 1]
                next_state = flow_config.get('flow_state_list')[state_index + 1]
            elif state_index == state_len_1:
                back_state = flow_config.get('flow_state_list')[state_index - 1]
                next_state = None
            elif state_index == 0:
                back_state = None
                next_state = flow_config.get('flow_state_list')[state_index + 1]

        return back_state, next_state

    def current_state_name(self, flow_config, state_index):
        return flow_config.get('flow_state_list')[state_index]

class NoUserBaseModel(models.Model, BaseModelAuto, BaseFunctions):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.extra_data = ExtraData()

    @staticmethod
    def default_if_falsy(obj, out='-'):
        """
        return `out` when obj value interpreted as False
        if exception raised return obj
        """
        try:
            if bool(obj):
                return obj
            else:
                return out
        except Exception as e:
            return obj

    def content_type(self):
        return ContentType.objects.get_for_model(self)

    created_date = models.DateTimeField(_('create_date'), auto_now_add=True)
    last_update_date = models.DateTimeField(_('last_update_date'), auto_now=True)

    is_deleted = models.BooleanField(default=False, verbose_name=_('is_deleted'))

    # object_uid = models.UUIDField(verbose_name=_("object_uid"), default=uuid.uuid4, unique=True)

    auto_complete = False
    insert_new = True
    absolute_url_create = None
    absolute_url_update = None
    absolute_url_delete = None
    absolute_url_view = None

    def auto_complete_func(self):
        ...

    is_public = False

    workflows = GenericRelation('workflow.Workflow', related_query_name="parent_object_wf")
    has_workflow = False
    notifications = GenericRelation('notifications.Messages', related_query_name="parent_object_no")
    change_logs = GenericRelation('changelog.ChangeLog', related_query_name="parent_object_no")
    comments = GenericRelation('comments.Comments', related_query_name="parent_object_no")
    images = GenericRelation('files.Image', related_query_name="parent_object_no")
    files = GenericRelation('files.File', related_query_name="parent_object_no")
    payments = GenericRelation('payment.GenericPaymentItem', related_query_name="payment_objects")
    submit_copy = False
    objects = BaseManager()

    def save_comment(self, request, COMMENT_FORM):
        # ToDo make dynamic
        app_label = self._meta.app_label
        model_name = self._meta.model_name
        ctt_id = ContentType.objects.get_for_model(self._meta.model).pk
        object_id = self.pk
        prefix = f'{app_label}__{model_name}__{ctt_id}__{object_id}'
        title = request.POST.get(f'{prefix}-comment_title')
        content = request.POST.get(f'{prefix}-comment_content')
        if title in ['C', 'D', 'E', 'F', 'G', 'H', 'I', 'J', 'K', 'P'] and not content:
            content = 'بدون توضیحات'
        comment_form = COMMENT_FORM(request.POST, prefix=prefix, initial={'comment_content': content})

        if comment_form.is_valid():
            comment_form.instance.extra_data.request = request
            cmnt = comment_form.save(commit=False)
            if cmnt.for_sku or cmnt.for_customer:
                cmnt.is_active = True
            cmnt.save()
            cmnt.save_image(
                request=request,
                image_groups=comment_form.image_groups,
                image_model=comment_form.image_model,
                obj=cmnt,
                input_prefix=f'{prefix}-image',
            )
            cmnt.save_file(
                request=request,
                file_groups=comment_form.file_groups,
                file_model=comment_form.file_model,
                obj=cmnt,
                input_prefix=f'{prefix}-file',
            )
        else:
            self.save_comment_(request)

    def get_content_type_forms(self):
        self.content_type_forms = list()
        if self.has_workflow:
            self.content_type_forms.append(self.workflows.model.form_class)

    def __str__(self):
        if self.auto_complete:
            return getattr(self, self.auto_complete)
        return super().__str__()

    def progress_from_create_date(self, total_hour=72):
        return utils.progress_value(self.created_date, timezone.now(), total_hour)

    @classmethod
    def content_type(cls):
        return ContentType.objects.get(model=cls.__name__.lower(), app_label=cls._meta.app_label.lower())

    @classmethod
    def all_workflows(cls):
        from workflow.models import WorkFlow
        # return WorkFlow.objects.filter(content_type=cls.content_type())
        cls.workflows = GenericRelation('workflow.Workflow', related_query_name="mooo")

    def set_public(self):
        self.objects.is_public = True

    def class_name(self):
        return f'{self.__class__}'

    class Meta:
        abstract = True
        ordering = ['-created_date']

    @property
    def elapsed_time(self):
        return elapsed_time(self.created_date)

    @property
    def jalali_last_update_date(self):
        return to_jalali_date(self.last_update_date)

    @property
    def formatted_last_update_date(self):
        return self.last_update_date.__format__('D:%Y %b %d')

    @property
    def jalali_created_date(self):
        return to_jalali_date(self.created_date)

    @staticmethod
    def save_file(request, file_groups, file_model, obj, form_idx=0, *args, **kwargs):
        """
        save file for related object (main model in `file` app)
        arg:
            request: user request
            file_groups = number of file groups
            file_model = file model ref
            obj = related object for save as contentType
            form_idx = form index for get html input name

        kwargs:
            input_prefix = for main form input name
            fk = in formset represent if parent form fk has related_name
        """
        input_prefix = kwargs.get('input_prefix')
        fk = kwargs.get('fk')

        for i in range(file_groups):
            if input_prefix:
                file_input_name = f'{input_prefix}_{i + 1}'
            else:
                # try:
                #     if fk:
                #         related_name = obj._meta.get_field(fk).related_query_name()
                #     else:
                #         related_name = f'{obj._meta.model_name}_set'
                # except Exception as e:
                #     related_name = f'{obj._meta.model_name}_set'
                #     print('error: ',  e.__traceback__.tb_lineno, e)
                related_name = fk
                file_input_name = f'{related_name}-{form_idx}-file_{i + 1}'
            files = request.FILES.getlist(file_input_name)
            upload_type = request.POST.get(f'{file_input_name}_upload_type')

            for file in files:
                file_model.objects.create(path=file, content_object=obj, group=i + 1, upload_type_id=upload_type)

    @staticmethod
    def save_image(request, image_groups, image_model, obj, form_idx=0, *args, **kwargs):
        """
        save image for related object (main model in `file` app)
        arg:
            request: user request
            image_groups = number of image groups
            image_model = image model ref
            obj = related object for save as contentType
            form_idx = form index for get html input name

        kwargs:
            input_prefix = for main form input name
            fk = in formset represent if parent form fk has related_name
        """
        input_prefix = kwargs.get('input_prefix')  # main form
        fk = kwargs.get('fk')  # form foreign key has related name

        for i in range(image_groups):
            if input_prefix:
                image_input_name = f'{input_prefix}_{i + 1}'
            else:
                # try:
                #     if fk:
                #         related_name = obj._meta.get_field(fk).related_query_name()
                #     else:
                #         related_name = f'{obj._meta.model_name}_set'
                # except Exception as e:
                #     related_name = f'{obj._meta.model_name}_set'
                #     print(e)
                related_name = fk
                image_input_name = f'{related_name}-{form_idx}-image_{i + 1}'
            alt_input_name = f''
            images = request.FILES.getlist(image_input_name)
            alt = request.POST.get(alt_input_name)

            if alt:
                try:
                    alt = alt.split('-')
                    if len(alt) < len(images):
                        alt.extend([''] * (len(images) - len(alt)))
                except Exception as e:
                    print('error: ', e.__traceback__.tb_lineno, e)
                    alt = [''] * len(images)
            else:
                alt = [''] * len(images)

            for idx, image in enumerate(images):
                image_model.objects.create(path=image, content_object=obj, group=i + 1, alt=alt[idx])

    """***NEW***"""
    # def save_payment(self, request, *args, **kwargs):
    def save_payment(self, request, payment_date, file_prefix, *args, **kwargs):
        from payment.models import GenericPaymentItem
        content_type = ContentType.objects.get_for_model(self._meta.model)
        payment = GenericPaymentItem.objects.create(**payment_date)

        payment.save_file(
            request=request,
            file_groups=1,
            file_model=payment.files.model,
            obj=payment,
            input_prefix=file_prefix,
        )

    def save_comment_(self, request, idx=None):
        from comments.models import Comments
        app_label = self._meta.app_label
        model_name = self._meta.model_name
        ctt_id = ContentType.objects.get_for_model(self._meta.model).pk
        obj_id = self.pk
        title = request.POST.get(f'{app_label}__{model_name}__{ctt_id}__{obj_id}-comment_title')
        image_prefix = f'{app_label}__{model_name}__{ctt_id}__{obj_id}-image'
        file_prefix = f'{app_label}__{model_name}__{ctt_id}__{obj_id}-file'
        comment_input_name = f'{app_label}__{model_name}__{ctt_id}__{obj_id}-comment_content'
        content = request.POST.get(comment_input_name)
        content_type = ContentType.objects.get_for_model(self._meta.model)
        if title in ['C', 'D', 'E', 'F', 'G', 'H', 'I', 'J', 'K', 'P'] and not content:
            content = 'بدون توضیحات'


        if content:
            comment = Comments.objects.create(
                comment_title=title,
                comment_content=content,
                content_type=content_type,
                object_id=self.pk,
                creator_user=request.user,
                editor_user=request.user,
                # images=image,
                # files=file
            )
            comment.save_image(
                request=request,
                image_groups=1,
                image_model=comment.images.model,
                obj=comment,
                input_prefix=image_prefix,
            )
            comment.save_file(
                request=request,
                file_groups=1,
                file_model=comment.files.model,
                obj=comment,
                input_prefix=file_prefix,
            )

    """***NEW***"""

    """***NEW***"""

    def save_additions(self, request):
        from additions.models import Additions
        from micmod_base.base import Currency

        addition_title = request.POST.get('addition_title', "no title")
        addition_description = request.POST.get('addition_description', "no description")
        addition_count = request.POST.get('addition_count', 0)
        addition_currency = request.POST.get('addition_currency', 1)
        currency = Currency.objects.get(pk=int(addition_currency))
        contenttype = ContentType.objects.get_for_model(self._meta.model)

        addition = Additions.objects.create(addition_title=addition_title,
                                            addition_description=addition_description,
                                            addition_count=addition_count or 0,
                                            addition_currency=currency,
                                            content_type=contenttype,
                                            object_id=self.pk,
                                            )
        addition.extra_data.request = request
        addition.save()
        # addition.save_user(request=request)

    """***NEW***"""

    def compare(self, excluded_keys=None):
        obj = self._meta.model.objects.full_queryset().get(pk=self.pk) if self.pk else None
        if excluded_keys is None:
            excluded_keys = list()
        excluded_keys.extend(['created_date', 'last_update_date', 'editor_user',
                              '_state', 'extra_data', 'excluded_fields', 'files_', 'images_'])
        return self._compare(obj, excluded_keys)

    def _compare(self, old_obj=None, excluded_keys=None):
        diff = {'fields': {}}
        if old_obj:
            new, old = self.__dict__, old_obj.__dict__
            for k, v in new.items():
                if k in excluded_keys:
                    continue
                try:
                    if v != old[k]:
                        diff['fields'].update({k: [v, old[k]]})
                except KeyError as e:
                    print(f'key error: {k} ', e.__traceback__.tb_lineno, e)
                except TypeError as e:
                    print('TypeError: ', e.__traceback__.tb_lineno, e)
        else:
            new = self.__dict__
            old = new.copy()
            for k, v in new.items():
                if k in excluded_keys:
                    continue
                try:
                    diff['fields'].update({k: [v, old[k]]})
                except Exception as e:
                    print('error: ', e.__traceback__.tb_lineno, e)
        return diff

    def save_log(self):
        # old = self._meta.model.objects.full_queryset().get(pk=self.pk) if self.pk else None
        return self.compare()

    def save(
        self, force_insert=False, force_update=False, using=None, update_fields=None
    ):
        action = 2 if self.pk else 1
        diff = ''
        if self._meta.app_label != 'changelog':
            diff = self.save_log()
        super().save(force_insert, force_update, using, update_fields)
        if self._meta.app_label != 'changelog':
            obj_s = json.dumps(diff, default=str)
            obj_struct = json.loads(obj_s)
            if obj_struct['fields']:
                obj = self.change_logs.create(
                                      diff_json=obj_struct,
                                      action=action)
                obj.extra_data.request = getattr(self.extra_data,'request', None)
                obj.save()

    @staticmethod
    def attach_image_file(obj, form=None):
        """attach image and file field to obj if exist"""
        # content_type = ContentType.objects.filter(app_label=obj._meta.app_label,
        #                                           model=obj._meta.model_name,
        #                                           ).first()
        if form is None or (form.image_groups and form.file_groups):
            images = obj.images#list(Image.objects.filter(content_type=content_type, object_id=obj.id))
            files = obj.files#list(File.objects.filter(content_type=content_type, object_id=obj.id))
            obj.images_ = images
            obj.files_ = files
        elif form.image_groups:
            images = obj.images#list(Image.objects.filter(content_type=content_type, object_id=obj.id))
            obj.images_ = images
        elif form.file_groups:
            files = obj.files#list(File.objects.filter(content_type=content_type, object_id=obj.id))
            obj.files_ = files
        return obj


class AbsBaseModel(NoUserBaseModel):
    creator_user = models.ForeignKey(User, on_delete=models.DO_NOTHING, null=True, blank=True,
                                     related_name='%(app_label)s_creator_%(model_name)s',
                                     verbose_name=_('creator_user'), )
    editor_user = models.ForeignKey(User, on_delete=models.DO_NOTHING, null=True, blank=True,
                                    related_name='%(app_label)s_updator_%(model_name)s',
                                    verbose_name=_('updator_user'))

    def save_user(self, request=None):
        try:
            request = request or getattr(self.extra_data,'request',None)
            if request:
                if self.creator_user:
                    self.editor_user = request.user
                else:
                    self.creator_user = request.user
                    self.editor_user = request.user
        except Exception as e:
            print('error: ', e.__traceback__.tb_lineno, e)

    def save(
        self, force_insert=False, force_update=False, using=None, update_fields=None
    ):
        self.save_user()
        super().save(force_insert, force_update, using, update_fields)

    @classmethod
    def active(cls, user):
        return len(cls.objects.get_access_object(user, q='active')) + 1000

    class Meta:
        abstract = True


class BaseModel(AbsBaseModel):
    code = models.CharField(_('code'), max_length=30, null=True, blank=True)
    title = models.CharField(max_length=100, blank=True, null=True, verbose_name=_('m-title'))
    group = models.IntegerField(_('group'), default=1)

    class Meta:
        abstract = True


class BaseModel2(AbsBaseModel):
    pass

    class Meta:
        abstract = True

    def save_user(self, request=None):
        try:
            if self.creator_user:
                self.editor_user = request.user
            else:
                self.creator_user = request.user
                self.editor_user = request.user
        except Exception as e:
            print('error: ', e.__traceback__.tb_lineno, e)


class BaseModeWF(BaseModel):
    ...
    last_work_flow = models.ForeignKey(WorkFlow, null=True, blank=True, verbose_name=_('las_work_flow'),
                                       on_delete=models.DO_NOTHING, related_name='%(app_label)s_wf_%(model_name)s')

    def submit_flow(self, request, is_new):
        self.flow_config = None
        raise NotImplemented

    def get_flow(self):
        content_type = ContentType.objects.filter(model=self._meta.model_name, app_label=self._meta.app_label).first()
        return WorkFlow.objects.filter(object_id=getattr(self, f'{WorkFlow._meta.pk.name}', None),
                                       content_type=content_type).order_by(WorkFlow._meta.pk.name)

    def get_last_flow(self):
        try:
            return self.get_flow().order_by('id').last() if self.get_flow() else None
        except Exception as e:
            print('error: ', __name__, 'line', e.__traceback__.tb_lineno, e)
            return None

    def _get_flow_state(self):
        try:
            if f := self.get_last_flow():
                return f.state
        except Exception as e:
            print('error: ', __name__, 'line', e.__traceback__.tb_lineno, e)
            return None

    def get_flow_index(self):
        state_list = self.flow_config.get('flow_state_list')

        if s := self._get_flow_state():
            if state_list.index(s) + 1 == len(state_list):
                self.active_state = False
            if f := self.get_last_flow():
                if f.wf_status == 1:  # if draft
                    return state_list.index(s) if state_list.index(s) < len(state_list) - 1 else len(state_list) - 1
                elif f.wf_status == 2:  # if back
                    return state_list.index(s) - 1 if state_list.index(s) < len(state_list) - 1 else len(state_list) - 2
                elif f.wf_status == 4:  # if change user
                    return state_list.index(s)
                elif f.wf_status == 5:  # if first draft
                    return 0

            return state_list.index(s) + 1 if state_list.index(s) < len(state_list) - 1 else len(state_list) - 1
        else:
            return 0

    class Meta:
        abstract = True


class BaseContentType(AbsBaseModel, BaseModelAuto):
    content_type = models.ForeignKey(ContentType, on_delete=models.DO_NOTHING)
    object_id = models.PositiveIntegerField()
    content_object = GenericForeignKey('content_type', 'object_id')

    def get_form(self,):
        return self.form_class

    as_table = 'templates/core/partial/table.html'
    as_list = 'templates/core/partial/list.html'

    class Meta:
        abstract = True


class BaseAbsContentType(models.Model, BaseModelAuto):
    content_type = models.ForeignKey(ContentType, on_delete=models.DO_NOTHING)
    object_id = models.PositiveIntegerField()
    content_object = GenericForeignKey('content_type', 'object_id')


    as_table = 'templates/core/partial/table.html'
    as_list = 'templates/core/partial/list.html'

    class Meta:
        abstract = True


class LogError(AbsBaseModel):
    error_message = models.TextField(verbose_name=_('error'), null=True, blank=True)
    error_type = models.CharField(max_length=255, verbose_name=_('code'), null=True, blank=True)
    file = models.TextField(verbose_name=_('file'))
    line_number = models.CharField(max_length=10, verbose_name=_('line_number'), null=True, blank=True)

    @classmethod
    def save_db(cls, request, e, file):
        data = {
            'error_message': e.args[0],
            'error_type': type(e).__name__,
            'file': file,
            'line_number': e.__traceback__.tb_lineno,
            "creator_user": request.user,
            "editor_user": request.user
        }
        cls.objects.create(**data)


class PinUrl(models.Model):
    title = models.CharField(max_length=255)
    url = models.TextField()
    is_active = models.BooleanField(default=True)
    user = models.ForeignKey(User, on_delete=models.DO_NOTHING)


class Work(AbsBaseModel):
    from_user = models.ForeignKey(User, on_delete=models.DO_NOTHING, related_name='work_from_user')
    to_users = models.ManyToManyField(User, related_name='work_to_user_list', help_text='انتخاب کاربرانی که میخواهید این اعلان را دریافت کنند')
    address = models.TextField(_('آدرس صفحه'),help_text='آدرس صفحه پرتال که کاربران باید به آن مراجعه کنند (به صورت پیشفرض صفحه فعلی در نظر گرفته میشود)')
    title = models.CharField(_('عنوان'), max_length=255)
    body = models.TextField(_('متن توضیحات'))
    remind_at = models.DateTimeField(_('یاد آوری'), null=True, blank=True)
    seen = models.BooleanField(_('دیده شده'), default=False)


class FiscalYearRef(models.Model):
    title = models.CharField(max_length=10)
    title_en = models.CharField(max_length=10)
    sepidar_id = models.PositiveIntegerField()


class PageVisit(models.Model):
    visit_date = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    session_id = models.CharField(max_length=255, null=True, blank=True)  # فیلد جدید
    is_unique = models.BooleanField(default=True)  # فیلد جدید

    def __str__(self):
        return f"Visit at {self.visit_date} from {self.session_id or self.ip_address}"


class VisitCounter(models.Model):
    total_visits = models.PositiveIntegerField(default=0)
    last_updated = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Total Visits: {self.total_visits}"

# Opt-in filter personalization models are registered with the core app.
from .saved_filter_models import SavedFilter, SavedFilterPageState  # noqa: E402,F401
