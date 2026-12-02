"""Validated filters: every condition must match the same customer contract."""
from django import forms
from django.db.models import Exists, OuterRef
from django.utils import timezone

from .models import CustomerContract


class CustomerContractFilterForm(forms.Form):
    financial_type = forms.ChoiceField(required=False, choices=[
        ('', 'همه'), ('rial', 'ریالی'), ('foreign', 'ارزی'), ('unknown', 'بررسی نشده'),
    ])
    currency = forms.ChoiceField(required=False, choices=[
        ('', 'همه'), ('yes', 'دارد'), ('no', 'ندارد'), ('unknown', 'بررسی نشده'),
    ])
    delay = forms.ChoiceField(required=False, choices=[
        ('', 'همه'), ('yes', 'دارد'), ('no', 'ندارد'), ('unknown', 'بررسی نشده'),
    ])
    currency_min = forms.DecimalField(required=False, min_value=0, max_digits=12, decimal_places=2)
    currency_max = forms.DecimalField(required=False, min_value=0, max_digits=12, decimal_places=2)
    delay_percent = forms.DecimalField(required=False, min_value=0, max_digits=12, decimal_places=2)
    delay_days = forms.IntegerField(required=False, min_value=1, max_value=2147483647)
    validity = forms.ChoiceField(required=False, choices=[
        ('', 'همه'), ('valid', 'معتبر'), ('expired', 'منقضی شده'),
    ])

    def clean(self):
        data = super().clean()
        low, high = data.get('currency_min'), data.get('currency_max')
        if low is not None and high is not None and low > high:
            self.add_error('currency_max', 'حداکثر درصد نباید کمتر از حداقل باشد.')
        return data


def filter_customers_by_contract(queryset, data, today=None):
    """Return a filtered customer queryset; invalid filters fail closed."""
    form = CustomerContractFilterForm(data, prefix='contract')
    if not form.is_valid():
        return queryset.none()
    values = form.cleaned_data
    if not any(value is not None and value != '' for value in values.values()):
        return queryset
    contracts = CustomerContract.objects.filter(customer_id=OuterRef('pk'), is_deleted=False)
    if values['financial_type']:
        contracts = contracts.filter(financial_contract_type=values['financial_type'])
    for key, field in (('currency', 'has_currency_adjustment'), ('delay', 'has_delay_adjustment')):
        if values[key]:
            contracts = contracts.filter(**{field: {'yes': True, 'no': False, 'unknown': None}[values[key]]})
    for key, lookup in (('currency_min', 'currency_change_percent__gte'), ('currency_max', 'currency_change_percent__lte'),
                        ('delay_percent', 'delay_change_percent'), ('delay_days', 'delay_days')):
        if values[key] is not None:
            flag = 'has_currency_adjustment' if key.startswith('currency') else 'has_delay_adjustment'
            contracts = contracts.filter(**{lookup: values[key], flag: True})
    today = today or timezone.localdate()
    if values['validity'] == 'valid':
        contracts = contracts.filter(contract_date__lte=today, contract_due_date__gte=today)
    elif values['validity'] == 'expired':
        contracts = contracts.filter(contract_date__isnull=False, contract_due_date__lt=today)
    return queryset.filter(Exists(contracts))
