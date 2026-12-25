"""Plan, stage or publish the initial Order and Packing scheduling configuration."""
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, connection, transaction

from order.scheduling_bootstrap import bootstrap
from workflow.scheduling.engine import SchedulingError


class Command(BaseCommand):
    help = 'Plan or initialize the reviewed central-arrival calendars and policies without scheduling jobs.'

    def add_arguments(self, parser):
        parser.add_argument('--username', required=True, help='Active scheduling operator.')
        parser.add_argument('--apply', action='store_true', help='Create missing drafts and import reviewed files.')
        parser.add_argument('--publish', action='store_true', help='Publish with --apply. Alone, preview publication.')

    def operator(self, username, apply, publish):
        User = get_user_model()
        try:
            user = User.objects.get(**{User.USERNAME_FIELD: username, 'is_active': True})
        except User.DoesNotExist as exc:
            raise CommandError('An existing active scheduling user is required.') from exc
        permissions = ['view_calendarversion', 'view_workflowschedulepolicy',
                       'add_calendardefinition', 'add_calendarversion']
        if apply:
            permissions += [
                'change_calendarversion', 'import_calendar_holidays',
                'add_workflowschedulepolicy', 'change_workflowschedulepolicy',
                'add_workflowcalendar', 'change_workflowcalendar',
                'add_workflowstagetiming', 'change_workflowstagetiming',
                'add_workflowtimingrule', 'add_workflowscheduletransition',
            ]
        if apply and publish:
            permissions += ['publish_schedule_calendar', 'publish_schedule_policy']
        missing = [name for name in permissions if not user.has_perm('workflow.' + name)]
        if missing:
            raise CommandError('Missing workflow permissions: ' + ', '.join(missing))
        return user

    def handle(self, *args, **options):
        apply, publish = options['apply'], options['publish']
        if connection.vendor != 'postgresql':
            raise CommandError('Scheduling bootstrap requires PostgreSQL.')
        if apply and (connection.in_atomic_block or not connection.get_autocommit()):
            raise CommandError('Run bootstrap as a standalone command for the read-only coverage audit.')
        user = self.operator(options['username'], apply, publish)
        report = StringIO()
        try:
            with transaction.atomic():
                published = bootstrap(user, apply=apply, publish=publish,
                                      write=lambda line: print(line, file=report))
                if published:
                    call_command('audit_workflow_scheduling', stdout=report, stderr=report)
        except (ValidationError, PermissionDenied, SchedulingError, DatabaseError, OSError, CommandError) as exc:
            detail = str(exc)
            if isinstance(exc, CommandError) and report.tell():
                detail = f'{report.getvalue().splitlines()[-1]} {detail}'
            detail = detail or type(exc).__name__
            raise CommandError(f'Scheduling bootstrap failed before commit: {detail}') from exc
        self.stdout.write(report.getvalue().rstrip())
        if not apply:
            self.stdout.write('Plan only. No configuration written. Use --apply to stage drafts or --apply --publish to finish.')
            return
        if not published:
            self.stdout.write('Audits deferred until both policies are published.')
            return
        # The existing coverage command owns its repeatable-read, read-only
        # transaction. Run it independently after the configuration commits.
        try:
            call_command('audit_workflow_scheduling', order_coverage=True,
                         stdout=self.stdout, stderr=self.stderr)
        except (CommandError, DatabaseError) as exc:
            raise CommandError(f'Configuration committed. Coverage audit failed: {exc}') from exc
        self.stdout.write('Scheduling bootstrap complete. Existing automation flags and forecast jobs preserved.')
