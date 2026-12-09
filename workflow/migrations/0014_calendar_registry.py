"""A1.1: schema and PostgreSQL guards for the independent calendar registry.

No data migration, seeds or changes to the existing scheduling tables.
"""
from django.conf import settings
from django.core.validators import RegexValidator
from django.db import migrations, models

DEFINITION = 'workflow_calendardefinition'
VERSION = 'workflow_calendarversion'
FUNCTION_SQL = (
    """
CREATE FUNCTION wf_cal_registry_guard_definition() RETURNS trigger LANGUAGE plpgsql AS $definition$
BEGIN
    IF TG_OP = 'INSERT' THEN
        IF NEW.last_version <> 0 THEN
            RAISE EXCEPTION 'New calendar identity must start with zero versions' USING ERRCODE = '23514';
        END IF;
        RETURN NEW;
    END IF;
    IF TG_OP = 'DELETE' THEN
        IF OLD.last_version > 0 THEN
            RAISE EXCEPTION 'Versioned calendar identity is protected' USING ERRCODE = '23514';
        END IF;
        RETURN OLD;
    END IF;
    IF (NEW.id, NEW.code) IS DISTINCT FROM (OLD.id, OLD.code) THEN
        RAISE EXCEPTION 'Calendar identity is immutable' USING ERRCODE = '23514';
    END IF;
    IF NEW.last_version IS DISTINCT FROM OLD.last_version AND (
        NEW.last_version <> OLD.last_version + 1 OR
        current_setting('portal.calendar_allocate', true) IS DISTINCT FROM OLD.id::text
    ) THEN
        RAISE EXCEPTION 'Use the calendar version allocation service' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$definition$;
""",
    """
CREATE FUNCTION wf_cal_registry_guard_version() RETURNS trigger LANGUAGE plpgsql AS $version$
DECLARE
    allocated integer;
BEGIN
    IF TG_OP = 'INSERT' THEN
        IF NEW.status <> 'draft' OR
           current_setting('portal.calendar_allocate', true) IS DISTINCT FROM NEW.definition_id::text THEN
            RAISE EXCEPTION 'Allocate a draft through the calendar service' USING ERRCODE = '23514';
        END IF;
        SELECT last_version INTO allocated FROM workflow_calendardefinition
            WHERE id = NEW.definition_id FOR UPDATE;
        IF allocated IS DISTINCT FROM NEW.version THEN
            RAISE EXCEPTION 'Invalid allocated calendar version' USING ERRCODE = '23514';
        END IF;
        RETURN NEW;
    END IF;
    IF OLD.status <> 'draft' THEN
        RAISE EXCEPTION 'Published calendar version is immutable' USING ERRCODE = '23514';
    END IF;
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    IF (NEW.id, NEW.definition_id, NEW.version, NEW.created_at, NEW.created_by_id)
        IS DISTINCT FROM (OLD.id, OLD.definition_id, OLD.version, OLD.created_at, OLD.created_by_id) THEN
        RAISE EXCEPTION 'Calendar version identity and creation audit are immutable' USING ERRCODE = '23514';
    END IF;
    IF NEW.status <> 'draft' THEN
        IF NEW.status <> 'published' OR
           current_setting('portal.calendar_publish', true) IS DISTINCT FROM OLD.id::text THEN
            RAISE EXCEPTION 'Use the validated calendar publication service' USING ERRCODE = '23514';
        END IF;
        IF EXISTS (SELECT 1 FROM workflow_calendarversion
                   WHERE definition_id=OLD.definition_id AND version>OLD.version AND status='published') THEN
            RAISE EXCEPTION 'A newer calendar version has already been published' USING ERRCODE = '23514';
        END IF;
        IF (to_jsonb(NEW) - 'status' - 'published_at' - 'published_by_id')
            IS DISTINCT FROM (to_jsonb(OLD) - 'status' - 'published_at' - 'published_by_id') THEN
            RAISE EXCEPTION 'Publication may only set publication metadata' USING ERRCODE = '23514';
        END IF;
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
    schema_editor.execute(f'CREATE TRIGGER wf_cal_registry_guard BEFORE INSERT OR UPDATE OR DELETE ON {DEFINITION} FOR EACH ROW EXECUTE FUNCTION wf_cal_registry_guard_definition()')
    schema_editor.execute(f'CREATE TRIGGER wf_cal_registry_guard BEFORE INSERT OR UPDATE OR DELETE ON {VERSION} FOR EACH ROW EXECUTE FUNCTION wf_cal_registry_guard_version()')


def uninstall(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return
    for table in (DEFINITION, VERSION):
        schema_editor.execute(f'DROP TRIGGER IF EXISTS wf_cal_registry_guard ON {table}')
    for name in ('definition', 'version'):
        schema_editor.execute(f'DROP FUNCTION IF EXISTS wf_cal_registry_guard_{name}()')


class Migration(migrations.Migration):
    dependencies = [
        ('workflow', '0013_scheduling_history_guards'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(
            name='CalendarDefinition',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('code', models.CharField(max_length=100, unique=True, validators=[RegexValidator(r'^[a-z][a-z0-9_]*\Z', 'Use a lowercase calendar code.')])),
                ('name', models.CharField(max_length=200)),
                ('description', models.TextField(blank=True)),
                ('last_version', models.PositiveIntegerField(default=0, editable=False)),
            ],
        ),
        migrations.CreateModel(
            name='CalendarVersion',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('definition', models.ForeignKey('workflow.calendardefinition', on_delete=models.PROTECT, related_name='versions')),
                ('version', models.PositiveIntegerField(editable=False)),
                ('name', models.CharField(max_length=200)),
                ('timezone', models.CharField(max_length=64, default='Asia/Tehran')),
                ('working_weekdays', models.JSONField(default=list)),
                ('holiday_mode', models.CharField(max_length=12, choices=[('official', 'Official holiday dataset'), ('none', 'No official dataset')], default='official')),
                ('status', models.CharField(max_length=10, choices=[('draft', 'Draft'), ('published', 'Published')], default='draft', editable=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('created_by', models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='created_calendar_versions', editable=False)),
                ('published_at', models.DateTimeField(null=True, blank=True, editable=False)),
                ('published_by', models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='published_calendar_versions', null=True, blank=True, editable=False)),
                ('description', models.TextField(blank=True)),
            ],
            options={
                'constraints': [
                    models.UniqueConstraint(fields=['definition', 'version'], name='wf_cal_registry_version'),
                    models.CheckConstraint(check=models.Q(version__gt=0), name='wf_cal_registry_version_gt0'),
                    models.CheckConstraint(check=models.Q(holiday_mode__in=['official', 'none']), name='wf_cal_registry_mode'),
                    models.CheckConstraint(check=(
                        models.Q(status='draft', published_at__isnull=True, published_by__isnull=True) |
                        models.Q(status='published', published_at__isnull=False, published_by__isnull=False)
                    ), name='wf_cal_registry_publication'),
                ],
                'permissions': [('publish_schedule_calendar', 'Can publish schedule calendar versions')],
            },
        ),
        migrations.RunPython(install, uninstall),
    ]
