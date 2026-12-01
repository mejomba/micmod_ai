from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [('inquiry', '0074_alter_currencyamount_created_date')]
    operations = [
        migrations.CreateModel(
            name='MarketCurrencyDailyRate',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('symbol', models.CharField(max_length=66)),
                ('day', models.DateField()),
                ('opening', models.DecimalField(max_digits=18, decimal_places=4)),
                ('low', models.DecimalField(max_digits=18, decimal_places=4)),
                ('high', models.DecimalField(max_digits=18, decimal_places=4)),
                ('closing', models.DecimalField(max_digits=18, decimal_places=4)),
                ('fetched_at', models.DateTimeField(auto_now=True)),
                ('currency', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='market_daily_rates', to='micmod_base.currency')),
            ],
            options={'ordering': ['day']},
        ),
        migrations.AddConstraint(
            model_name='marketcurrencydailyrate',
            constraint=models.UniqueConstraint(fields=('currency', 'symbol', 'day'), name='unique_market_currency_symbol_day'),
        ),
    ]
