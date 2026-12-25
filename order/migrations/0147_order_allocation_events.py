"""Transactional, quantity-specific evidence for allocation history.

The trigger captures ordinary ORM saves, bulk writes, raw SQL and deletions.
Only selected fields are recorded; unrelated changes do not create events.
No historical data is backdated. Existing rows have unknown creation evidence
unless a later, verified event establishes a new allocation.
"""
from django.db import migrations, models
import django.utils.timezone

TABLES = (
    ('order_order', 'order', 'quantity,quantity_trade,quantity_mac,is_deleted,is_wh,is_bazar,cancel,sales_admin_cancel,is_over'),
    ('order_gio', 'gio', 'is_deleted'),
    ('order_packing', 'packing', 'is_deleted'),
    ('order_gioitem', 'gio_item', 'order_id,gio_id,quantity,is_deleted'),
    ('order_packingitem', 'packing_item', 'order_id,packing_id,quantity,is_deleted'),
)
EVENT_TABLE = 'order_orderallocationevent'

CAPTURE_SQL = """
CREATE FUNCTION ord_alloc_capture() RETURNS trigger LANGUAGE plpgsql AS $capture$
DECLARE
    old_data jsonb;
    new_data jsonb;
    old_order bigint;
    new_order bigint;
    subject bigint;
    selected_fields text[] := string_to_array(TG_ARGV[1], ',');
BEGIN
    IF TG_OP <> 'INSERT' THEN
        SELECT jsonb_object_agg(key, value) INTO old_data
        FROM jsonb_each(to_jsonb(OLD)) WHERE key = ANY(selected_fields);
        subject := OLD.id;
    END IF;
    IF TG_OP <> 'DELETE' THEN
        SELECT jsonb_object_agg(key, value) INTO new_data
        FROM jsonb_each(to_jsonb(NEW)) WHERE key = ANY(selected_fields);
        subject := NEW.id;
    END IF;
    IF TG_OP = 'UPDATE' AND old_data IS NOT DISTINCT FROM new_data THEN
        RETURN NEW;
    END IF;
    IF TG_ARGV[0] = 'order' THEN
        IF TG_OP <> 'INSERT' THEN old_order := OLD.id; END IF;
        IF TG_OP <> 'DELETE' THEN new_order := NEW.id; END IF;
    ELSIF TG_ARGV[0] IN ('gio_item', 'packing_item') THEN
        old_order := (old_data->>'order_id')::bigint;
        new_order := (new_data->>'order_id')::bigint;
    END IF;
    INSERT INTO order_orderallocationevent
        (kind, subject_id, operation, old_order_id, new_order_id,
         "before", "after", recorded_at, transaction_id)
    VALUES (TG_ARGV[0], subject, TG_OP, old_order, new_order,
            old_data, new_data, clock_timestamp(), txid_current()::text);
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END;
$capture$;
"""

GUARD_SQL = """
CREATE FUNCTION ord_alloc_guard() RETURNS trigger LANGUAGE plpgsql AS $guard$
BEGIN
    RAISE EXCEPTION 'Allocation event history is append-only' USING ERRCODE = '23514';
END;
$guard$;
"""


def install(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return
    schema_editor.execute(CAPTURE_SQL)
    schema_editor.execute(GUARD_SQL)
    for table, kind, fields in TABLES:
        schema_editor.execute(
            f"CREATE TRIGGER ord_alloc_capture AFTER INSERT OR UPDATE OR DELETE ON {table} "
            f"FOR EACH ROW EXECUTE FUNCTION ord_alloc_capture('{kind}', '{fields}')"
        )
    schema_editor.execute(
        f'CREATE TRIGGER ord_alloc_guard BEFORE UPDATE OR DELETE ON {EVENT_TABLE} '
        'FOR EACH ROW EXECUTE FUNCTION ord_alloc_guard()'
    )


def uninstall(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return
    for table, _, _ in TABLES:
        schema_editor.execute(f'DROP TRIGGER IF EXISTS ord_alloc_capture ON {table}')
    schema_editor.execute(f'DROP TRIGGER IF EXISTS ord_alloc_guard ON {EVENT_TABLE}')
    schema_editor.execute('DROP FUNCTION IF EXISTS ord_alloc_capture()')
    schema_editor.execute('DROP FUNCTION IF EXISTS ord_alloc_guard()')


class Migration(migrations.Migration):
    dependencies = [('order', '0146_scheduling_transport_choices')]

    operations = [
        migrations.CreateModel(
            name='OrderAllocationEvent',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('kind', models.CharField(max_length=16, choices=[
                    ('order', 'Order'), ('gio', 'GIO'), ('packing', 'Packing'),
                    ('gio_item', 'GIO item'), ('packing_item', 'Packing item')])),
                ('subject_id', models.PositiveBigIntegerField()),
                ('operation', models.CharField(max_length=6, choices=[
                    ('INSERT', 'Insert'), ('UPDATE', 'Update'), ('DELETE', 'Delete')])),
                ('old_order_id', models.PositiveBigIntegerField(null=True, blank=True)),
                ('new_order_id', models.PositiveBigIntegerField(null=True, blank=True)),
                ('before', models.JSONField(null=True, blank=True)),
                ('after', models.JSONField(null=True, blank=True)),
                ('recorded_at', models.DateTimeField(default=django.utils.timezone.now, editable=False)),
                ('transaction_id', models.CharField(max_length=32)),
            ],
            options={
                'ordering': ['id'],
                'indexes': [
                    models.Index(fields=['kind', 'subject_id', 'id'], name='ord_alloc_subject_idx'),
                    models.Index(fields=['old_order_id', 'id'], name='ord_alloc_old_order_idx'),
                    models.Index(fields=['new_order_id', 'id'], name='ord_alloc_new_order_idx'),
                ],
            },
        ),
        migrations.RunPython(install, uninstall),
    ]
