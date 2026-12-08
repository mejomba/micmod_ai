from decimal import Decimal

from django.db import migrations, models
from django.db.models import Q
from django.core.validators import MinValueValidator


class Migration(migrations.Migration):
    dependencies = [
        ('extra_data', '0131_customer_legal_profiles'),
    ]

    operations = [
        migrations.AddField(model_name='customercontract', name='financial_contract_type', field=models.CharField('نوع مالی قرارداد', max_length=7, choices=[('rial', 'ریالی'), ('foreign', 'ارزی'), ('unknown', 'بررسی نشده')], default='unknown')),
        migrations.AddField(model_name='customercontract', name='has_currency_adjustment', field=models.BooleanField('بند تعدیل نرخ ارز', null=True, blank=True, default=None)),
        migrations.AddField(model_name='customercontract', name='currency_change_percent', field=models.DecimalField('حد مجاز تغییر نرخ ارز (درصد)', max_digits=12, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(Decimal('0.01'))])),
        migrations.AddField(model_name='customercontract', name='has_delay_adjustment', field=models.BooleanField('بند تعدیل دیرکرد', null=True, blank=True, default=None)),
        migrations.AddField(model_name='customercontract', name='delay_change_percent', field=models.DecimalField('درصد تغییر مانده حساب', max_digits=12, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(Decimal('0.01'))])),
        migrations.AddField(model_name='customercontract', name='delay_days', field=models.PositiveIntegerField('تعداد روز دیرکرد', null=True, blank=True, validators=[MinValueValidator(1)])),
        migrations.AddConstraint(model_name='customercontract', constraint=models.CheckConstraint(name='cc_financial_type_valid', check=Q(financial_contract_type__in=['rial', 'foreign', 'unknown']))),
        migrations.AddConstraint(model_name='customercontract', constraint=models.CheckConstraint(name='cc_currency_adjustment_valid', check=(Q(has_currency_adjustment=True, currency_change_percent__isnull=False, currency_change_percent__gt=0) | ((Q(has_currency_adjustment=False) | Q(has_currency_adjustment__isnull=True)) & Q(currency_change_percent__isnull=True))))),
        migrations.AddConstraint(model_name='customercontract', constraint=models.CheckConstraint(name='cc_delay_adjustment_valid', check=(Q(has_delay_adjustment=True, delay_change_percent__isnull=False, delay_change_percent__gt=0, delay_days__isnull=False, delay_days__gt=0) | ((Q(has_delay_adjustment=False) | Q(has_delay_adjustment__isnull=True)) & Q(delay_change_percent__isnull=True, delay_days__isnull=True))))),
    ]
