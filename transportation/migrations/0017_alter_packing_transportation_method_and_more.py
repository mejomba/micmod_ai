from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('transportation', '0016_train_method')]

    operations = [
        migrations.AlterField(
            model_name='packing',
            name='transportation_method',
            field=models.CharField(
                choices=[
                    ('express', 'حمل اکسپرس'),
                    ('air', 'حمل هوایی'),
                    ('sea', 'حمل دریایی'),
                    ('train', 'حمل زمینی'),
                ],
                default='air',
                max_length=20,
                verbose_name='روش حمل',
            ),
        ),
        migrations.AlterField(
            model_name='transportationcalender',
            name='shipment_type',
            field=models.CharField(
                choices=[
                    ('express', 'حمل اکسپرس'),
                    ('air', 'حمل هوایی'),
                    ('sea', 'حمل دریایی'),
                    ('train', 'حمل زمینی'),
                ],
            ),
        ),
    ]
