"""A1.3a: additive exact-version policy calendar link and independent snapshot."""
from django.db import migrations, models


FUNCTION_SQL = (
    """
CREATE FUNCTION wf_sched_link_guard_calendar() RETURNS trigger LANGUAGE plpgsql AS $calendar$
DECLARE
    source_status text;
    protected_change boolean;
BEGIN
    IF (NEW.central_calendar_version_id IS NULL) <> (NEW.central_calendar_snapshot IS NULL) THEN
        RAISE EXCEPTION 'Central calendar link and snapshot must be paired' USING ERRCODE='23514';
    END IF;
    IF NEW.central_calendar_version_id IS NOT NULL THEN
        SELECT status INTO source_status FROM workflow_calendarversion
            WHERE id=NEW.central_calendar_version_id;
        IF source_status IS DISTINCT FROM 'published' THEN
            RAISE EXCEPTION 'Only published central calendar versions may be linked' USING ERRCODE='23514';
        END IF;
    END IF;
    IF TG_OP='INSERT' THEN
        protected_change := NEW.central_calendar_version_id IS NOT NULL;
    ELSE
        protected_change :=
            (OLD.central_calendar_version_id IS NOT NULL OR NEW.central_calendar_version_id IS NOT NULL)
            AND (OLD.central_calendar_version_id, OLD.central_calendar_snapshot,
                 OLD.timezone, OLD.working_weekdays) IS DISTINCT FROM
                (NEW.central_calendar_version_id, NEW.central_calendar_snapshot,
                 NEW.timezone, NEW.working_weekdays);
    END IF;
    IF protected_change AND current_setting('portal.scheduling_calendar_link', true)
        IS DISTINCT FROM NEW.policy_id::text THEN
        RAISE EXCEPTION 'Use the central calendar materialization service' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END;
$calendar$;
""",
    """
CREATE FUNCTION wf_sched_link_guard_exception() RETURNS trigger LANGUAGE plpgsql AS $exception$
DECLARE
    old_calendar bigint;
    new_calendar bigint;
    linked_policy bigint;
BEGIN
    IF TG_OP <> 'INSERT' THEN old_calendar := OLD.calendar_id; END IF;
    IF TG_OP <> 'DELETE' THEN new_calendar := NEW.calendar_id; END IF;
    -- The existing wf_sched_guard trigger runs first (alphabetical order)
    -- and serializes configuration writes against the owning policy.
    FOR linked_policy IN SELECT policy_id FROM workflow_workflowcalendar
        WHERE id IN (old_calendar,new_calendar) AND central_calendar_version_id IS NOT NULL
    LOOP
        IF current_setting('portal.scheduling_calendar_link', true) IS DISTINCT FROM linked_policy::text THEN
            RAISE EXCEPTION 'Linked calendar exceptions are materialized and cannot be edited independently'
                USING ERRCODE='23514';
        END IF;
    END LOOP;
    IF TG_OP='DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END;
$exception$;
""",
)


def install(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return
    for sql in FUNCTION_SQL:
        schema_editor.execute(sql)
    schema_editor.execute('CREATE TRIGGER wf_sched_link_guard BEFORE INSERT OR UPDATE '
                          'ON workflow_workflowcalendar FOR EACH ROW '
                          'EXECUTE FUNCTION wf_sched_link_guard_calendar()')
    schema_editor.execute('CREATE TRIGGER wf_sched_link_guard BEFORE INSERT OR UPDATE OR DELETE '
                          'ON workflow_workflowcalendarexception FOR EACH ROW '
                          'EXECUTE FUNCTION wf_sched_link_guard_exception()')


def uninstall(apps, schema_editor):
    # Reversing the schema must not silently turn a linked policy into a legacy
    # calendar with lost provenance. Reversal is safe only before any links.
    if schema_editor.connection.vendor == 'postgresql':
        # The migration is atomic. Exclude new links until schema rollback
        # completes, so a link cannot slip between this check and DROP COLUMN.
        schema_editor.execute('LOCK TABLE workflow_workflowcalendar IN ACCESS EXCLUSIVE MODE')
    calendar = apps.get_model('workflow', 'WorkflowCalendar')
    if calendar.objects.using(schema_editor.connection.alias).filter(
            central_calendar_version__isnull=False).exists():
        raise RuntimeError('Cannot reverse central calendar link migration while linked calendars exist.')
    if schema_editor.connection.vendor != 'postgresql':
        return
    for table in ('workflow_workflowcalendar', 'workflow_workflowcalendarexception'):
        schema_editor.execute(f'DROP TRIGGER IF EXISTS wf_sched_link_guard ON {table}')
    for name in ('calendar', 'exception'):
        schema_editor.execute(f'DROP FUNCTION IF EXISTS wf_sched_link_guard_{name}()')


class Migration(migrations.Migration):
    dependencies = [('workflow', '0015_calendar_day_data')]
    operations = [
        migrations.AddField(
            model_name='workflowcalendar', name='central_calendar_version',
            field=models.ForeignKey('workflow.CalendarVersion', on_delete=models.PROTECT,
                                    null=True, blank=True, editable=False, related_name='policy_calendars'),
        ),
        migrations.AddField(
            model_name='workflowcalendar', name='central_calendar_snapshot',
            field=models.JSONField(null=True, blank=True, editable=False),
        ),
        migrations.AddConstraint(
            model_name='workflowcalendar',
            constraint=models.CheckConstraint(
                check=(models.Q(central_calendar_version__isnull=True, central_calendar_snapshot__isnull=True) |
                       models.Q(central_calendar_version__isnull=False, central_calendar_snapshot__isnull=False)),
                name='wf_sched_calendar_link_pair',
            ),
        ),
        migrations.RunPython(install, uninstall),
    ]
