from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ('order', '0148_scheduling_saved_view'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='PackingProposal',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('quantity', models.DecimalField(max_digits=13, decimal_places=4,
                                                 validators=[MinValueValidator(Decimal('0.0001'))])),
                ('note', models.CharField(max_length=255, blank=True)),
                ('status', models.CharField(max_length=9, choices=[('pending', 'Pending'), ('confirmed', 'Confirmed'),
                                                                  ('cancelled', 'Cancelled')], default='pending')),
                ('revision', models.PositiveBigIntegerField(default=1)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('closed_at', models.DateTimeField(blank=True, null=True)),
                ('confirmed_item_id', models.PositiveBigIntegerField(blank=True, null=True, unique=True)),
                ('created_by', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,
                                               related_name='+', to=settings.AUTH_USER_MODEL)),
                ('updated_by', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,
                                               related_name='+', to=settings.AUTH_USER_MODEL)),
                ('closed_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT,
                                              related_name='+', to=settings.AUTH_USER_MODEL)),
                ('packing', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,
                                            related_name='+', to='order.packing')),
                ('order', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,
                                          related_name='+', to='order.order')),
            ],
            options={
                'indexes': [models.Index(fields=['packing', 'status'], name='ord_packing_proposal_state')],
                'constraints': [
                    models.UniqueConstraint(fields=['packing', 'order'], condition=models.Q(status='pending'),
                                            name='ord_packing_proposal_pending'),
                    models.CheckConstraint(
                        check=models.Q(quantity__gt=0, quantity__lte=Decimal('999999999.9999'), revision__gte=1),
                        name='ord_packing_proposal_quantity',
                    ),
                    models.CheckConstraint(
                        check=(
                            models.Q(status='pending', closed_by__isnull=True, closed_at__isnull=True,
                                     confirmed_item_id__isnull=True)
                            | (
                                models.Q(closed_by__isnull=False, closed_at__isnull=False, revision__gte=2)
                                & (
                                    models.Q(status='cancelled', confirmed_item_id__isnull=True)
                                    | models.Q(status='confirmed', confirmed_item_id__isnull=False,
                                               confirmed_item_id__gt=0)
                                )
                            )
                        ),
                        name='ord_packing_proposal_result',
                    ),
                ],
            },
        ),
    ]
