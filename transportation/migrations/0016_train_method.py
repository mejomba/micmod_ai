from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('transportation', '0015_transportationcalender_transporter_company')]
    operations = [
        migrations.AlterField(model_name='tradetransportationmethod', name='method', field=models.CharField(choices=[('AIR', 'حمل هوایی'), ('SEA', 'حمل دریایی'), ('EXPRESS', 'حمل اکسپرس'), ('TRAIN', 'حمل زمینی')], default='SEA', verbose_name='method')),
    ]
