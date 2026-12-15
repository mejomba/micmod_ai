from django import forms
from django.db.models import Q
from django_select2.forms import ModelSelect2MultipleWidget
from jalali_date.widgets import AdminJalaliDateWidget

from core.forms import CustomBaseModelForm
from files.models import File, Image
from micmod_base.base import Currency
from tools.utils import show_error, c_get
from .models import PriceInquiryFile, PriceInquiryResult, SalesPriceInqueryLog, InquiryResult, Supplier, \
    InquiryResultVariant, CurrencyAmount
from extra_data.models import Item, PriceSettings, Customer

from translator import get_text as _

from django_select2 import forms as s2forms
from jalali_date.fields import JalaliDateField


class ParentItemWidget(s2forms.ModelSelect2Widget):
    search_fields = [
        "part_number__icontains",
        "sku__icontains",
    ]


class SkuCreateForm(CustomBaseModelForm):
    image_groups = 2
    file_groups = 1
    image_model = Image
    file_model = File
    has_file = True
    has_image = True
    crispy = True

    class Meta:
        model = Item
        exclude = ['group']
        widgets = {
            'parent': ParentItemWidget,
        }

    def __init__(self, *args, **kwargs):
        request = access = form_constraint = formset_constraint = form_constraint_read = form_constraint_hide = formset_constraint_read = formset_constraint_hide = None
        if self.form_state is None:
            if kwargs.get('initial') and (c := kwargs.get('initial').get('constraint')):
                self.form_state = c.get('form_state')
            elif kwargs.get('constraint'):
                self.form_state = kwargs.get('constraint').get('form_state')

        if self.form_state is not None:
            if kwargs.get('initial') and (c := kwargs.get('initial').get('constraint')):
                form_constraint = c.pop('form_constraint')  # remove unnecessary kwargs
                formset_constraint = c.pop('formset_constraint')  # remove unnecessary kwargs
                request = c.pop('request')  # remove unnecessary kwargs
                access = c.get('wf_access')
            elif kwargs.get('constraint'):
                form_constraint = kwargs.get('constraint').get('form_constraint')
                formset_constraint = kwargs.get('constraint').get('formset_constraint')
                request = kwargs.get('constraint').get('request')
                access = kwargs.get('constraint').get('wf_access')
                kwargs.pop('constraint')  # remove unnecessary kwargs

            form_constraint_read = form_constraint[self.form_state].get('read')
            form_constraint_hide = form_constraint[self.form_state].get('hide')
            formset_constraint_read = formset_constraint[self.form_state][0].get('read')
            formset_constraint_hide = formset_constraint[self.form_state][0].get('hide')

        kwargs.pop('constraint', None)
        super().__init__(*args, **kwargs)

        if not self.instance.trade_transportation_method_json and self.instance.pk:
            self.fields['trade_transportation_method_json'].initial = self.instance.purchase_group.trade_transportation_method_json

        if request and not request.user.is_superuser:
            if form_constraint_hide:
                self.make_hidden(form_constraint_hide)
            if form_constraint_read:
                self.make_disable(form_constraint_read)
            if formset_constraint_hide:
                self.make_hidden(formset_constraint_hide)
            if formset_constraint_read:
                self.make_disable(formset_constraint_read)

            if 'wh_user' in request.user.groups.values_list('name', flat=True):
                for name, field in self.fields.items():
                    if name not in ['image_1', 'image_2', 'file_1', 'batch_type', 'batch_count', 'count_in_box',
                                    'count_in_main_box', 'location_in_wh']:
                        field.widget.attrs['readonly'] = 'readonly'
                        field.widget.attrs['class'] = field.widget.attrs.get('class', '') + ' bg-light-secondary'
                        self.make_disable([name])
                        self.make_optional([name])

        if request and not (request.user.is_superuser or request.user.groups.filter(name='total_admin').exists()):
            self.make_disable(['train_extra_cost_percentage'])

        if not access:
            self.make_disable(self.fields)
            self.enable = False

        self.make_optional(['brand', 'quality', 'sale_group',
                            'customs_group',
                            'package', 'batch_type', 'batch_count',
                            'image_1', 'image_2', 'file_1',
                            'extra_cost_percentage', 'express_extra_cost_percentage',
                            'air_extra_cost_percentage', 'sea_extra_cost_percentage', 'train_extra_cost_percentage',])
        self.make_disable(['sku', 'sepidar_id_0'])
        # try:
        #     initial = kwargs.get('initial')
        #     if initial:
        #         permission_access = initial.get('permission_access')
        #         # self.set_field_level_permission(permission_access.get('fields'), permission_access.get('action'))
        #         self.set_field_level_permission(permission_access)
        # except Exception as e:
        #     print(e)
        #
        # if not self.initial.get('create') and not self.initial.get('wf_access'):
        #     self.make_disable(self.fields)
        #     self.enable = False

    def save(self, commit=True):
        return super().save(commit=True)


class PriceInquiryFileSKUWidget(s2forms.ModelSelect2Widget):
    search_fields = [
        "sku__icontains",
        "part_number__icontains",
    ]


class PriceInquiryFileCreateForm(CustomBaseModelForm):
    crispy = True
    image_groups = 1
    image_model = Image
    # sku_c = forms.CharField(max_length=100, label=_('sku'))

    class Meta:
        model = PriceInquiryFile
        exclude = ['group']

        widgets = {
            'item': PriceInquiryFileSKUWidget,
        }

    def __init__(self, *args, **kwargs):
        try:
            kwargs.pop('constraint')
        except:
            try:
                kwargs.pop('initial').pop('constraint')
            except:
                pass
            print('err cons')
        super(PriceInquiryFileCreateForm, self).__init__(*args, **kwargs)
        self.make_optional(['image_1'])
        # self.make_hidden(['item'])


class PriceInquiryResultCreateForm(CustomBaseModelForm):
    image_groups = 1
    file_groups = 1
    image_model = Image
    file_model = File
    update_price = forms.BooleanField(widget=forms.CheckboxInput(), label=_('update_price'), required=False)

    class Meta:
        model = PriceInquiryResult
        exclude = ['group','price_update_date']

        widgets = {
            'sku': PriceInquiryFileSKUWidget,
        }
        
    def __init__(self, *args, **kwargs):
        request = access = form_constraint = formset_constraint = form_constraint_read = form_constraint_hide = formset_constraint_read = formset_constraint_hide = None
        if self.form_state is None:
            if kwargs.get('initial') and (c := kwargs.get('initial').get('constraint')):
                self.form_state = c.get('form_state')
            elif kwargs.get('constraint'):
                self.form_state = kwargs.get('constraint').get('form_state')

        if self.form_state is not None:
            if kwargs.get('initial') and (c := kwargs.get('initial').get('constraint')):
                form_constraint = c.pop('form_constraint')  # remove unnecessary kwargs
                formset_constraint = c.pop('formset_constraint')  # remove unnecessary kwargs
                request = c.pop('request')  # remove unnecessary kwargs
                access = c.get('wf_access')
            elif kwargs.get('constraint'):
                form_constraint = kwargs.get('constraint').get('form_constraint')
                formset_constraint = kwargs.get('constraint').get('formset_constraint')
                request = kwargs.get('constraint').get('request')
                access = kwargs.get('constraint').get('wf_access')
                kwargs.pop('constraint')  # remove unnecessary kwargs

            form_constraint_read = form_constraint[self.form_state].get('read') if form_constraint else None
            form_constraint_hide = form_constraint[self.form_state].get('hide') if form_constraint else None
            formset_constraint_read = formset_constraint[self.form_state][0].get('read') if formset_constraint else None
            formset_constraint_hide = formset_constraint[self.form_state][0].get('hide') if formset_constraint else None

        super(PriceInquiryResultCreateForm, self).__init__(*args, **kwargs)
        self.make_optional(['image_1', 'file_1'])
        self.make_hidden(['price_inquiry_file'])
        self.fields['active'].initial = True

        kwargs.pop('constraint', None)
        super().__init__(*args, **kwargs)

        if request and not request.user.is_superuser:
            if form_constraint_hide:
                self.make_hidden(form_constraint_hide)
            if form_constraint_read:
                self.make_disable(form_constraint_read)
            if formset_constraint_hide:
                self.make_hidden(formset_constraint_hide)
            if formset_constraint_read:
                self.make_disable(formset_constraint_read)

        # if not access:
        #     self.make_disable(self.fields)
        #     self.enable = False

        # try:
        #     initial = kwargs.get('initial')
        #     print(__file__, 'initial in formset ===== ', initial)
        #     if initial:
        #         permission_access = initial.get('permission_access')
        #         # self.set_field_level_permission(permission_access.get('fields'), permission_access.get('action'))
        #         self.set_field_level_permission(initial)
        # except Exception as e:
        #     show_error(e, __file__)


class PriceInquiryResult2CreateForm(CustomBaseModelForm):
    image_groups = 1
    file_groups = 1
    image_model = Image
    file_model = File
    update_price = forms.BooleanField(widget=forms.CheckboxInput(), label=_('update_price'), required=False)
    submit_for_qi = forms.BooleanField(widget=forms.CheckboxInput(), label=_('submit_for_qi'), required=False)

    class Meta:
        model = PriceInquiryResult
        exclude = ['group', 'price_update_date']

        # widgets = {
        #     'sku': PriceInquiryFileSKUWidget,
        # }

    def __init__(self, *args, **kwargs):
        try:
            kwargs.pop('constraint')
        except:
            try:
                kwargs.pop('initial').pop('constraint')
            except:
                pass
            print('err cons')
        super(PriceInquiryResult2CreateForm, self).__init__(*args, **kwargs)
        # self.fields['variants_json'] = forms.HiddenInput()
        self.fields['sku_c'] = forms.CharField(max_length=100, widget=forms.TextInput(attrs={'class': 'form-control'}), required=False)
        # self.fields['payment_method'] = forms.ChoiceField(widget=forms.Select(attrs={'class': 'form-control'}))
        self.make_optional(['image_1', 'file_1'])
        self.make_hidden(['price_inquiry_file', 'sku',])
        self.fields['active'].initial = True
        self.fields['sku_c'].initial = self.instance.sku.c_get('sku')
        try:
            # user = self.instance.c_get('user')#kwargs.get('initial').get('user')
            # user = kwargs.get('initial').get('user')
            user = self.instance.c_get('user')
            if user:
                if not user.c_get('is_superuser'):
                    g = user.groups.values_list('name', flat=True)
                    if 'total_admin' in g or user.is_superuser:
                        base_group = 'all'
                        # qs = InquiryResultVariant.objects.all()
                    elif 'trade_user' in g or 'trade_admin' in g:
                        # qs = InquiryResultVariant.objects.filter(base_group='trade')
                        base_group = 'trade'
                    elif 'bazar_user' in g or 'bazar_admin' in g:
                        # qs = InquiryResultVariant.objects.filter(base_group='bazar')
                        base_group = 'bazar'
                    else:
                        qs = InquiryResultVariant.objects.none()
                        base_group = 'None'
                else:
                    base_group = 'all'
                qs = InquiryResultVariant.objects.all() if base_group == 'all' else InquiryResultVariant.objects.filter(
                        base_group=base_group)
                self.fields['inquiry_type'] = forms.ModelChoiceField(
                    queryset=qs,
                    widget=forms.Select(attrs={'class': 'form-control'}),
                    initial=self.instance.inquiry_type or qs.first().pk if qs.first() else 0
                )
                qs = Supplier.objects.all() if base_group == 'all' else Supplier.objects.filter(
                        base_group=base_group)
                self.fields['supplier'] = forms.ModelChoiceField(
                    queryset=qs,
                    widget=forms.Select(attrs={'class': 'form-control'}),
                    initial=self.instance.supplier or qs.first().pk if qs.first() else 0
                )
                if base_group == 'bazar' and self.instance.c_get('is_new'):
                    qs = Currency.objects.all()
                    self.instance.currency_type = qs.first()
                    self.fields['currency_type'] = forms.ModelChoiceField(
                        queryset=qs,
                        widget=forms.Select(attrs={'class': 'form-control'}),
                        initial=self.instance.currency_type if qs.first() else None
                    )
                elif base_group == 'trade' and not self.instance.pk:
                    self.make_required(['currency_type'])
            if self.instance.id:
                self.make_disable(['sku_c'])
        except Exception as e:
            show_error(e, __file__)

        try:
            initial = kwargs.get('initial')
            # print(__file__, 'initial in formset ===== ', initial)
            if initial:
                self.set_field_level_permission(initial)
        except Exception as e:
            show_error(e, __file__)


class SalesPriceInqueryLogForm(CustomBaseModelForm):
    sku_c = forms.CharField(max_length=100, label=_('sku'))
    party_code_c = forms.CharField(required=False, label='مشتری')

    class Meta:
        model = SalesPriceInqueryLog
        fields = ['sku_c', 'sku', 'party_code_c', 'party_code', 'quantity', 'grade', 'payment_method', 'currency', 'price_setting']

    def __init__(self, *args, **kwargs):
        super(SalesPriceInqueryLogForm, self).__init__(*args, **kwargs)
        request = None
        if c := self.initial.get('constraint'):
            request = c.get('request')
        elif c := self.initial.get('request'):
            request = c
        self.fields['sku'].widget = forms.HiddenInput()
        self.fields['party_code'].widget = forms.HiddenInput()
        self.fields['payment_method'] = forms.ChoiceField(widget=forms.Select(attrs={'class': 'form-control'}))
        # self.fields['party_code'] = forms.ModelChoiceField(
        #                                                     queryset=Customer.objects.all(),
        #                                                     widget=forms.Select(attrs={'class': 'form-control'})
        #                                                 )

        self.fields['grade'] = forms.ChoiceField(widget=forms.Select(attrs={'class': 'form-control'}))
        for field_name, field in self.fields.items():
            if 1 == 2:#field_name in ['sku_c','quantity','sku','party_code']:
                field.widget.attrs['onkeydown'] = "refresh_data(event)"
            else:
                field.widget.attrs['onchange'] = "refresh_data(event)"

        if all_trade_prices := self.initial.get('all_trade_active_prices'):
            self.fields['all_trade_prices'] = forms.ChoiceField(widget=forms.RadioSelect, choices=all_trade_prices,
                                                                initial=self.initial.get('trade_price'))
            self.fields['all_trade_prices'].widget.attrs['onchange'] = "refresh_data(event)"

        if all_bazar_prices := self.initial.get('all_bazar_active_prices'):
            self.fields['all_bazar_prices'] = forms.ChoiceField(widget=forms.RadioSelect, choices=all_bazar_prices,
                                                                initial=self.initial.get('bazar_price'))
            self.fields['all_bazar_prices'].widget.attrs['onchange'] = "refresh_data(event)"

        if request and not request.user.is_superuser:
            ps = PriceSettings.objects.none()
            for user_group in request.user.groups.values_list('name', flat=True):
                ps |= PriceSettings.objects.filter(Q(permission_json__group__icontains=user_group))
            ps |= PriceSettings.objects.filter(Q(permission_json__user__icontains='all') | Q(permission_json__user__icontains=request.user.username))
            self.fields['price_setting'] = forms.ModelChoiceField(widget=forms.Select(attrs={'class': 'w-100 form-control'}),
                                                                         queryset=ps,
                                                                         )
            self.fields['price_setting'].widget.attrs['onchange'] = "refresh_data(event)"


class InquiryResultForm(CustomBaseModelForm):

    class Meta:
        model = InquiryResult
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        kwargs.pop('constraint', None)
        super(InquiryResultForm, self).__init__(*args, **kwargs)
        self.fields['price_update_date'] = JalaliDateField(label=_('price_update_date'), required=False,
                                                           widget=forms.HiddenInput())
        self.fields['goods_last_sale'] = JalaliDateField(label=_('goods_last_sale'), required=False,
                                                         widget=forms.HiddenInput())
        self.fields['goods_q_last_sale'] = JalaliDateField(label=_('goods_q_last_sale'), required=False,
                                                           widget=forms.HiddenInput())
        self.fields['goods_market_date'] = JalaliDateField(label=_('goods_q_last_sale'), required=False,
                                                           widget=forms.HiddenInput())

        self.make_hidden(self.fields)


class SupplierModelForm(CustomBaseModelForm):

    class Meta:
        model = Supplier
        fields = ['title', 'country', 'city', 'trade_transportation_method_json', 'base_group']

    def __init__(self, *args, **kwargs):
        kwargs.pop('constraint', None)
        super(SupplierModelForm, self).__init__(*args, **kwargs)


class CurrencyAmountForm(CustomBaseModelForm):

    class Meta:
        model = CurrencyAmount
        exclude = ['group']


    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['created_date'] = JalaliDateField(label=_('created_date'), widget=AdminJalaliDateWidget(attrs={'class': 'form-control'}), required=True)

    #     request = access = form_constraint = formset_constraint = form_constraint_read = form_constraint_hide = formset_constraint_read = formset_constraint_hide = None
    #     if kwargs.get('initial') and (c := kwargs.get('initial').get('constraint')):
    #         request = access = c.get('request')
    #
    #     # if request:
    #     #     if not request.user.is_superuser:
    #     #         self.make_disable(self.fields)

