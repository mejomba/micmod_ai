from django.db import migrations, models
from django.core.validators import MinValueValidator


class Migration(migrations.Migration):
    dependencies = [('extra_data', '0133_customer_contract_strict_conditions')]
    operations = [
        migrations.AddField(model_name='pricesettings', name='train_transportation_cost', field=models.FloatField(blank=True, null=True, validators=[MinValueValidator(0)], verbose_name='هزینه حمل زمینی')),
        migrations.AddField(model_name='pricesettings', name='train_extra_percent', field=models.PositiveSmallIntegerField(blank=True, null=True, default=0, verbose_name='درصد اضافی (زمینی)')),
        migrations.AddField(model_name='purchasegroup', name='train_transportation', field=models.FloatField(default=1, validators=[MinValueValidator(0)], verbose_name='ضریب حمل زمینی')),
        migrations.AddField(model_name='item', name='train_extra_cost_percentage', field=models.FloatField(blank=True, null=True, default=0, verbose_name='%ه.م کالا زمینی')),
    ]
