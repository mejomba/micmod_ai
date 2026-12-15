from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('inquiry', '0075_marketcurrencydailyrate')]
    operations = [
        migrations.AddField(model_name='inquiryresult', name='train_transportation_cost_1', field=models.FloatField(blank=True, null=True, verbose_name='قیمت زمینی (ریال)')),
        migrations.AddField(model_name='inquiryresult', name='train_transportation_cost_2', field=models.FloatField(blank=True, null=True, verbose_name='قیمت زمینی سفارش جدید (ریال)')),
        migrations.AddField(model_name='inquiryresult', name='train_transportation_cost_3', field=models.FloatField(blank=True, null=True, verbose_name='قیمت زمینی (یوان)')),
    ]
