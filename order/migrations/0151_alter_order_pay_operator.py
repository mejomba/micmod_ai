from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('order', '0150_packing_comment')]

    operations = [
        migrations.AlterField(
            model_name='order',
            name='pay_operator',
            field=models.CharField(
                blank=True,
                choices=[('mac', 'مک'), ('luise', 'لویس'), ('iranpaid', 'iranpaid')],
                null=True,
                verbose_name='مسئول پرداخت',
            ),
        ),
    ]
