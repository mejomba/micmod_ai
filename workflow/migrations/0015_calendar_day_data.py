"""A1.2: version-local holiday datasets, overrides and PostgreSQL guards."""
from django.conf import settings
from django.db import migrations, models
from django.utils import timezone

CHILDREN = ('workflow_calendarimportbatch', 'workflow_calendarholiday', 'workflow_calendaroverride')
VERSION = 'workflow_calendarversion'
FUNCTION_SQL = (
    """
CREATE FUNCTION wf_cal_guard_child() RETURNS trigger LANGUAGE plpgsql AS $child$
DECLARE
    parent_id bigint;
    batch_id bigint;
    parent_status text;
    parent_mode text;
    batch_start date;
    batch_end date;
BEGIN
    IF TG_TABLE_NAME = 'workflow_calendarholiday' THEN
        IF TG_OP = 'UPDATE' AND NEW.batch_id IS DISTINCT FROM OLD.batch_id THEN
            RAISE EXCEPTION 'Cannot reparent calendar holiday' USING ERRCODE='23514';
        END IF;
        IF TG_OP = 'DELETE' THEN batch_id := OLD.batch_id; ELSE batch_id := NEW.batch_id; END IF;
        SELECT version_id, start_date, end_date INTO parent_id, batch_start, batch_end
            FROM workflow_calendarimportbatch WHERE id=batch_id;
        IF TG_OP <> 'DELETE' AND (NEW.date < batch_start OR NEW.date > batch_end) THEN
            RAISE EXCEPTION 'Holiday outside dataset range' USING ERRCODE='23514';
        END IF;
    ELSE
        IF TG_OP = 'UPDATE' AND NEW.version_id IS DISTINCT FROM OLD.version_id THEN
            RAISE EXCEPTION 'Cannot reparent calendar data' USING ERRCODE='23514';
        END IF;
        IF TG_OP = 'DELETE' THEN parent_id := OLD.version_id; ELSE parent_id := NEW.version_id; END IF;
    END IF;
    SELECT status, holiday_mode INTO parent_status, parent_mode
        FROM workflow_calendarversion WHERE id=parent_id FOR UPDATE;
    IF parent_status IS DISTINCT FROM 'draft' THEN
        RAISE EXCEPTION 'Published or missing calendar version is protected' USING ERRCODE='23514';
    END IF;
    IF current_setting('portal.calendar_children', true) IS DISTINCT FROM parent_id::text THEN
        RAISE EXCEPTION 'Use the calendar dataset service' USING ERRCODE='23514';
    END IF;
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    IF TG_TABLE_NAME = 'workflow_calendarimportbatch' THEN
        IF parent_mode <> 'official' THEN
            RAISE EXCEPTION 'Calendar does not use official datasets' USING ERRCODE='23514';
        END IF;
        IF TG_OP = 'UPDATE' AND (
            (to_jsonb(NEW) - 'active' - 'replacement_reason') IS DISTINCT FROM
            (to_jsonb(OLD) - 'active' - 'replacement_reason') OR
            NOT OLD.active OR NEW.active OR btrim(NEW.replacement_reason) = ''
        ) THEN
            RAISE EXCEPTION 'Dataset provenance is immutable; supersede it instead' USING ERRCODE='23514';
        END IF;
        IF NEW.active AND EXISTS (
            SELECT 1 FROM workflow_calendarimportbatch b
            WHERE b.version_id=parent_id AND b.active AND b.id IS DISTINCT FROM NEW.id
                AND b.start_date <= NEW.end_date AND b.end_date >= NEW.start_date
        ) THEN
            RAISE EXCEPTION 'Overlapping active calendar datasets' USING ERRCODE='23514';
        END IF;
    END IF;
    RETURN NEW;
END;
$child$;
""",
    """
CREATE FUNCTION wf_cal_guard_dataset_version() RETURNS trigger LANGUAGE plpgsql AS $version$
BEGIN
    IF (NEW.timezone, NEW.holiday_mode) IS DISTINCT FROM (OLD.timezone, OLD.holiday_mode)
       AND (EXISTS (SELECT 1 FROM workflow_calendarimportbatch WHERE version_id=OLD.id)
            OR EXISTS (SELECT 1 FROM workflow_calendaroverride WHERE version_id=OLD.id)) THEN
        RAISE EXCEPTION 'Calendar with day data cannot change timezone or holiday mode' USING ERRCODE='23514';
    END IF;
    IF OLD.status='draft' AND NEW.status='published' AND NEW.holiday_mode='official'
       AND NOT EXISTS (SELECT 1 FROM workflow_calendarimportbatch WHERE version_id=OLD.id
                       AND active AND completeness='complete') THEN
        RAISE EXCEPTION 'Official calendar requires a complete dataset' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END;
$version$;
""",
)


def install(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return
    for sql in FUNCTION_SQL:
        schema_editor.execute(sql)
    for table in CHILDREN:
        schema_editor.execute(f'CREATE TRIGGER wf_cal_data_guard BEFORE INSERT OR UPDATE OR DELETE ON {table} FOR EACH ROW EXECUTE FUNCTION wf_cal_guard_child()')
    schema_editor.execute(f'CREATE TRIGGER wf_cal_data_guard BEFORE UPDATE ON {VERSION} FOR EACH ROW EXECUTE FUNCTION wf_cal_guard_dataset_version()')


def uninstall(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return
    for table in (*CHILDREN, VERSION):
        schema_editor.execute(f'DROP TRIGGER IF EXISTS wf_cal_data_guard ON {table}')
    for name in ('child', 'dataset_version'):
        schema_editor.execute(f'DROP FUNCTION IF EXISTS wf_cal_guard_{name}()')


class Migration(migrations.Migration):
    dependencies = [
        ('workflow', '0014_calendar_registry'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(
            name='CalendarImportBatch',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('version', models.ForeignKey('workflow.calendarversion', on_delete=models.CASCADE, related_name='holiday_batches')),
                ('source', models.CharField(max_length=250)),
                ('reference', models.CharField(max_length=1000)),
                ('start_date', models.DateField()),
                ('end_date', models.DateField()),
                ('completeness', models.CharField(max_length=10, choices=[('complete', 'Complete'), ('partial', 'Partial')])),
                ('digest', models.CharField(max_length=64)),
                ('row_count', models.PositiveIntegerField()),
                ('imported_at', models.DateTimeField(default=timezone.now, editable=False)),
                ('imported_by', models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='calendar_imports')),
                ('active', models.BooleanField(default=True)),
                ('replacement_reason', models.TextField(blank=True)),
            ],
            options={
                'constraints': [
                    models.CheckConstraint(check=models.Q(start_date__lte=models.F('end_date')), name='wf_cal_batch_range'),
                    models.CheckConstraint(check=models.Q(completeness__in=['complete', 'partial']), name='wf_cal_batch_completeness'),
                    models.CheckConstraint(check=models.Q(row_count__lte=5000), name='wf_cal_batch_row_limit'),
                    models.UniqueConstraint(fields=['version', 'start_date', 'end_date'], condition=models.Q(active=True), name='wf_cal_active_batch_range'),
                ],
                'permissions': [('import_calendar_holidays', 'Can import calendar holidays')],
            },
        ),
        migrations.CreateModel(
            name='CalendarHoliday',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('batch', models.ForeignKey('workflow.calendarimportbatch', on_delete=models.CASCADE, related_name='holidays')),
                ('date', models.DateField()),
                ('is_working_day', models.BooleanField()),
                ('description', models.CharField(max_length=255)),
            ],
            options={'constraints': [
                models.UniqueConstraint(fields=['batch', 'date'], name='wf_cal_holiday_date'),
            ]},
        ),
        migrations.CreateModel(
            name='CalendarOverride',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('version', models.ForeignKey('workflow.calendarversion', on_delete=models.CASCADE, related_name='day_overrides')),
                ('date', models.DateField()),
                ('is_working_day', models.BooleanField()),
                ('reason', models.CharField(max_length=255)),
                ('created_at', models.DateTimeField(default=timezone.now, editable=False)),
                ('created_by', models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='created_calendar_overrides')),
                ('updated_at', models.DateTimeField(default=timezone.now, editable=False)),
                ('updated_by', models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='updated_calendar_overrides')),
            ],
            options={
                'constraints': [
                    models.UniqueConstraint(fields=['version', 'date'], name='wf_cal_override_date'),
                    models.CheckConstraint(check=~models.Q(reason=''), name='wf_cal_override_reason'),
                ],
                'permissions': [('manage_calendar_overrides', 'Can manage calendar day overrides')],
            },
        ),
        migrations.RunPython(install, uninstall),
    ]
