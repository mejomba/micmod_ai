from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('order', '0151_alter_order_pay_operator'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='MarketPurchaseAttempt',
            fields=[
                ('submission_id', models.UUIDField(primary_key=True, serialize=False)),
                ('actor', models.ForeignKey(on_delete=models.PROTECT, related_name='+', to=settings.AUTH_USER_MODEL)),
                ('fingerprint', models.CharField(max_length=64)),
                ('supplier_ref', models.PositiveBigIntegerField()),
                ('state', models.CharField(choices=[
                    ('sending', 'Sending'), ('success', 'Success'), ('rejected', 'Rejected'),
                    ('unknown', 'Unknown'), ('reconciled_success', 'Reconciled'),
                    ('confirmed_absent', 'Absent'),
                ], db_index=True, max_length=20)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('invoice_id', models.PositiveBigIntegerField(null=True, unique=True)),
                ('invoice_number', models.CharField(blank=True, max_length=64)),
                ('outcome', models.JSONField(default=dict)),
                ('reviewer', models.ForeignKey(null=True, on_delete=models.PROTECT, related_name='+',
                                               to=settings.AUTH_USER_MODEL)),
                ('reviewed_at', models.DateTimeField(null=True)),
                ('evidence', models.JSONField(default=dict)),
                ('justification', models.TextField(blank=True)),
            ],
        ),
        migrations.CreateModel(
            name='MarketPurchaseAttemptLine',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('attempt', models.ForeignKey(on_delete=models.PROTECT, related_name='lines',
                                              to='order.marketpurchaseattempt')),
                ('order', models.ForeignKey(on_delete=models.PROTECT, related_name='purchase_attempt_lines',
                                            to='order.orderbazar')),
                ('item_ref', models.PositiveBigIntegerField()),
                ('quantity', models.PositiveBigIntegerField()),
                ('snapshot', models.JSONField()),
                ('invoice_line_id', models.PositiveBigIntegerField(null=True, unique=True)),
            ],
            options={'constraints': [
                models.UniqueConstraint(fields=('attempt', 'order'), name='unique_market_attempt_order'),
            ]},
        ),
    ]
