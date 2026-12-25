"""Read-only deployment diagnostics; never creates or recalculates forecasts."""
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, connection, transaction
from django.utils import timezone
from workflow.scheduling.engine import SchedulingError
from workflow.scheduling.models import WorkflowForecast, WorkflowForecastRefresh
from workflow.scheduling.policies import select_policy
from workflow.scheduling.registry import registry
from workflow.scheduling.scheduler import compile_policy
from order.scheduling_rules import POLICY_CODE


class Command(BaseCommand):
    help = 'Check scheduling database guards, effective policies and queue without writes.'

    def add_arguments(self, parser):
        parser.add_argument('--order-coverage', action='store_true',
                            help='Add aggregate Order coverage from a read-only PostgreSQL snapshot.')

    def handle(self, *args, **options):
        if not options.get('order_coverage'):
            return self._audit()

        from order.forecast_coverage import report_order_coverage

        if connection.vendor != 'postgresql' or connection.in_atomic_block or not connection.get_autocommit():
            raise CommandError('Order coverage requires a standalone PostgreSQL transaction.')
        try:
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
                    cursor.execute('SELECT transaction_timestamp()')
                    now = cursor.fetchone()[0]
                issues = self._audit(now)
                report_order_coverage(now, self.stdout.write)
                if issues:
                    raise CommandError('Scheduling deployment checks failed.')
        except ContentType.DoesNotExist:
            raise CommandError('Order content type is missing. Check the installed schema.') from None
        except (DatabaseError, ValidationError, ValueError, TypeError, KeyError, AttributeError):
            raise CommandError('Order coverage could not verify the database or scheduling evidence.') from None

    def _audit(self, now=None):
        issues=[]
        self.stdout.write('Database vendor: '+connection.vendor)
        if connection.vendor != 'postgresql':
            issues.append('Production scheduling requires PostgreSQL.')
        else:
            tables = ('workflowschedulepolicy','workflowcalendar','workflowcalendarexception',
                'workflowstagetiming','workflowtimingrule','workflowscheduletransition',
                'workflowforecast','workflowforecaststep','workflowforecastanchor')
            with connection.cursor() as cursor:
                cursor.execute('SHOW server_version')
                self.stdout.write('PostgreSQL: '+str(cursor.fetchone()[0]))
                for name in tables:
                    table='workflow_'+name
                    cursor.execute("""SELECT tgenabled FROM pg_trigger
                        WHERE tgrelid=to_regclass(%s) AND tgname='wf_sched_guard' AND NOT tgisinternal""",[table])
                    row=cursor.fetchone()
                    if row is None or row[0] not in ('O','A'):
                        issues.append('Missing/disabled guard: '+table)
            self.stdout.write('Guard tables checked: '+str(len(tables)))
        for key in ('order','packing'):
            policy=select_policy(key,POLICY_CODE,as_of=now)
            if policy is None:
                issues.append('Missing effective policy: '+key)
                continue
            try:
                compile_policy(policy,registry.by_key(key))
            except (SchedulingError,ValueError,TypeError,KeyError) as exc:
                issues.append('Invalid policy %s' % key if now else 'Invalid policy %s: %s' % (key,exc))
            self.stdout.write('%s effective policy: v%s (ID %s)' % (key,policy.version,policy.pk))
        pending=WorkflowForecastRefresh.objects.count()
        retrying=WorkflowForecastRefresh.objects.filter(attempts__gt=0).count()
        delayed=WorkflowForecastRefresh.objects.filter(available_at__gt=now or timezone.now()).count()
        self.stdout.write('Pending jobs: %s; retrying: %s; delayed: %s' % (pending,retrying,delayed))
        self.stdout.write('Current forecasts: %s' % WorkflowForecast.objects.filter(is_current=True).count())
        for issue in issues:
            self.stderr.write(issue)
        if issues:
            if now is not None:
                return issues
            raise CommandError('Scheduling deployment checks failed.')
        self.stdout.write(self.style.SUCCESS('Scheduling deployment checks passed (not a replacement for tests).'))
