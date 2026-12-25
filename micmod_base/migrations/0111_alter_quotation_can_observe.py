from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('micmod_base', '0110_quotation_sale_type_multi_condition')]

    operations = [
        migrations.AlterField(
            model_name='quotation',
            name='can_observe',
            field=models.BooleanField(default=False),
        ),
    ]
