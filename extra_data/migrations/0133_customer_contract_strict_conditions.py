from django.db import migrations, models
from django.db.models import Q


def clear_inactive_conditions(apps, schema_editor):
    Contract = apps.get_model('extra_data', 'CustomerContract')
    contracts = Contract._base_manager.using(schema_editor.connection.alias)
    contracts.filter(
        Q(has_currency_adjustment=False) | Q(has_currency_adjustment__isnull=True),
        currency_change_percent__isnull=False,
    ).update(currency_change_percent=None)
    contracts.filter(
        Q(has_delay_adjustment=False) | Q(has_delay_adjustment__isnull=True),
    ).filter(
        Q(delay_change_percent__isnull=False) | Q(delay_days__isnull=False),
    ).update(delay_change_percent=None, delay_days=None)

    # PostgreSQL may have pending deferred constraint trigger events after
    # UPDATE. Flush them before the following ALTER TABLE operations, while
    # preserving the atomic migration and its rollback guarantees.
    if schema_editor.connection.vendor == 'postgresql':
        schema_editor.execute('SET CONSTRAINTS ALL IMMEDIATE')


class Migration(migrations.Migration):
    dependencies = [
        ('extra_data', '0132_customer_contract_financial_conditions'),
    ]

    operations = [
        migrations.RunPython(clear_inactive_conditions, migrations.RunPython.noop),
        migrations.RemoveConstraint(model_name='customercontract', name='cc_currency_adjustment_valid'),
        migrations.RemoveConstraint(model_name='customercontract', name='cc_delay_adjustment_valid'),
        migrations.AddConstraint(model_name='customercontract', constraint=models.CheckConstraint(name='cc_currency_adjustment_valid', check=(Q(has_currency_adjustment=True, has_currency_adjustment__isnull=False, currency_change_percent__isnull=False, currency_change_percent__gt=0) | ((Q(has_currency_adjustment=False) | Q(has_currency_adjustment__isnull=True)) & Q(currency_change_percent__isnull=True))))),
        migrations.AddConstraint(model_name='customercontract', constraint=models.CheckConstraint(name='cc_delay_adjustment_valid', check=(Q(has_delay_adjustment=True, has_delay_adjustment__isnull=False, delay_change_percent__isnull=False, delay_change_percent__gt=0, delay_days__isnull=False, delay_days__gt=0) | ((Q(has_delay_adjustment=False) | Q(has_delay_adjustment__isnull=True)) & Q(delay_change_percent__isnull=True, delay_days__isnull=True))))),
    ]
