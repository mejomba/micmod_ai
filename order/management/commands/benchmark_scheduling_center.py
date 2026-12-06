"""Read-only, scoped centre benchmark; never print SQL or report content."""
import json
from time import perf_counter

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.http import QueryDict
from django.test import RequestFactory
from contextlib import nullcontext
from order.scheduling_profile import profile_run, profile_summary, record_query
from order.scheduling_profile_detail import detail_run, detail_summary, record_execute, explain_summary

from order.scheduling_center_views import scheduling_center
from order.scheduling_dashboard_views import scheduling_dashboard
from order.scheduling_jit import dashboard_jit_scope


class QueryMetrics:
    def __init__(self):
        self.count = 0
        self.seconds = 0.0

    def __call__(self, execute, sql, params, many, context):
        start = perf_counter()
        try:
            return execute(sql,params,many,context)
        finally:
            self.count += 1
            elapsed = perf_counter()-start
            self.seconds += elapsed
            record_query(elapsed)
            record_execute(elapsed, sql, params, many)


class Command(BaseCommand):
    help = 'Benchmark a permitted scheduling centre report on PostgreSQL, read-only.'

    def add_arguments(self, parser):
        parser.add_argument('--username',required=True)
        parser.add_argument('--report',choices=('centre','dashboard'),default='centre')
        parser.add_argument('--query',default='kind=order&lang=en')
        parser.add_argument('--repeat',type=int,default=3)
        parser.add_argument('--profile',action='store_true',help='Dashboard phase wall/SQL execute timings (no report data).')
        parser.add_argument('--profile-detail',action='store_true',help='Detailed cohort diagnostics; requires --profile.')
        parser.add_argument('--explain',action='store_true',help='Estimated, redacted plans after final sample; requires --profile-detail.')

    def handle(self,*args,**options):
        if connection.vendor!='postgresql' or connection.in_atomic_block:
            raise CommandError('Requires PostgreSQL and a standalone transaction.')
        raw = options['query']
        if not 1<=options['repeat']<=5 or len(raw)>4096:
            raise CommandError('Repeat must be 1–5 and query at most 4096 characters.')
        params = QueryDict(raw,mutable=True)
        if 'saved_view' in params:
            raise CommandError('Use explicit report criteria, not saved view IDs.')
        dashboard = options['report']=='dashboard'
        profiling = options['profile']
        detailed = options['profile_detail']
        explain = options['explain']
        if detailed and not profiling:
            raise CommandError('--profile-detail requires --profile.')
        if explain and not detailed:
            raise CommandError('--explain requires --profile-detail.')
        if profiling and not dashboard:
            raise CommandError('--profile requires --report dashboard.')
        if dashboard and any(key in params for key in ('export','lookup','_fragment')):
            raise CommandError('Dashboard accepts explicit dashboard filters only.')
        if not dashboard and params.get('export')!='xlsx' and 'lookup' not in params:
            params['_fragment']='1'
        view = scheduling_dashboard if dashboard else scheduling_center
        path = '/order/scheduling-dashboard/' if dashboard else '/order/scheduling-center/'
        factory = RequestFactory()
        samples = []
        plans = None
        # PostgreSQL itself enforces read-only on the default report DB.
        # Run on isolated representative test data, not a production workload.
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute('SET TRANSACTION READ ONLY')
            for index in range(options['repeat']):
                user = get_user_model()._default_manager.filter(username=options['username'],is_active=True).first()
                if user is None:
                    raise CommandError('Active benchmark user not found.')
                request = factory.get(path+'?'+params.urlencode())
                request.user = user
                request.session = {}
                metrics = QueryMetrics()
                capture = explain and index == options['repeat'] - 1
                with (detail_run(capture=capture) if detailed else nullcontext()) as detail:
                    # Exclude diagnostic hook setup and EXPLAIN from sample time.
                    start = perf_counter()
                    try:
                        with (profile_run() if profiling else nullcontext()) as profile:
                            with connection.execute_wrapper(metrics):
                                response = view(request)
                    except PermissionDenied:
                        raise CommandError('User is not permitted to run the selected report.') from None
                    if response.status_code!=200:
                        raise CommandError('Report returned HTTP %s; narrow or correct filters.' % response.status_code)
                    elapsed = (perf_counter()-start)*1000
                    sample = {'queries':metrics.count,'db_ms':round(metrics.seconds*1000,2),
                        'total_ms':round(elapsed,2),'response_bytes':len(response.content)}
                    if profiling:
                        sample['phases'] = profile_summary(profile)
                        sample['other_ms'] = round(max(0,elapsed-sum(row['wall_ms'] for row in profile.values())),2)
                    if detailed:
                        sample['details'] = detail_summary(detail, profile)
                        sample['jit_scope'] = detail['jit_scope']
                    if capture:
                        # The timed report already restored its JIT setting.
                        # Re-enter the same policy for estimated plans only.
                        with dashboard_jit_scope():
                            plans = explain_summary(detail, connection)
                    samples.append(sample)
        # Only numeric plan summaries, never raw filters, usernames, SQL or report cells.
        output = {'samples':samples}
        if explain:
            output['estimated_plans'] = plans
        self.stdout.write(json.dumps(output,ensure_ascii=False))
