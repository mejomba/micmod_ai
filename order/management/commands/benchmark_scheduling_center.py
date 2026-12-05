"""Read-only, scoped centre benchmark; never print SQL or report content."""
import json
from time import perf_counter

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.http import QueryDict
from django.test import RequestFactory

from order.scheduling_center_views import scheduling_center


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
            self.seconds += perf_counter()-start


class Command(BaseCommand):
    help = 'Benchmark a permitted scheduling centre report on PostgreSQL, read-only.'

    def add_arguments(self, parser):
        parser.add_argument('--username',required=True)
        parser.add_argument('--query',default='kind=order&lang=en')
        parser.add_argument('--repeat',type=int,default=3)

    def handle(self,*args,**options):
        if connection.vendor!='postgresql' or connection.in_atomic_block:
            raise CommandError('Requires PostgreSQL and a standalone transaction.')
        raw = options['query']
        if not 1<=options['repeat']<=5 or len(raw)>4096:
            raise CommandError('Repeat must be 1–5 and query at most 4096 characters.')
        params = QueryDict(raw,mutable=True)
        if 'saved_view' in params:
            raise CommandError('Use explicit report criteria, not saved view IDs.')
        if params.get('export')!='xlsx' and 'lookup' not in params:
            params['_fragment']='1'
        factory = RequestFactory()
        samples = []
        # PostgreSQL itself enforces read-only on the default report DB.
        # Run on isolated representative test data, not a production workload.
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute('SET TRANSACTION READ ONLY')
            for _ in range(options['repeat']):
                user = get_user_model()._default_manager.filter(username=options['username'],is_active=True).first()
                if user is None:
                    raise CommandError('Active benchmark user not found.')
                request = factory.get('/order/scheduling-center/?'+params.urlencode())
                request.user = user
                request.session = {}
                metrics = QueryMetrics()
                start = perf_counter()
                try:
                    with connection.execute_wrapper(metrics):
                        response = scheduling_center(request)
                except PermissionDenied:
                    raise CommandError('User is not permitted to run the selected report.') from None
                if response.status_code!=200:
                    raise CommandError('Report returned HTTP %s; narrow or correct filters.' % response.status_code)
                samples.append({'queries':metrics.count,'db_ms':round(metrics.seconds*1000,2),
                    'total_ms':round((perf_counter()-start)*1000,2),'response_bytes':len(response.content)})
        # Do not output raw filters, usernames, SQL, query plans or report cells.
        self.stdout.write(json.dumps({'samples':samples},ensure_ascii=False))
