"""Read-only export benchmark; no file is retained and no row contents are printed."""
import json
from itertools import islice
from statistics import median
from time import perf_counter

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.test import RequestFactory

from order.datatable_export import (
    BATCH_SIZE, export_columns, file_export, order_datatable_export, plain_cell,
    selected_export_columns, validated_parameters,
)
from order.views import OrderDataTableListView


def make_request(user, opts):
    factory = RequestFactory()
    request = factory.post('/order/list/export/')
    request.user = user
    view = OrderDataTableListView()
    view.setup(request)
    view.initialize(request)
    available = [column['name'] for column in export_columns(view, user)]
    names = available if opts['columns'] == 'all' else [
        name.strip() for name in opts['columns'].split(',') if name.strip()
    ]
    if not names or len(set(names)) != len(names) or set(names) - set(available):
        raise CommandError('Invalid export columns. Allowed: ' + ', '.join(available))
    payload = {
        'q': opts['q'], 'draw': '1', 'start': '0', 'length': '20',
        'search[value]': opts['search'], 'export_format': opts['format'],
        'export_columns': json.dumps(names),
        'payment_filter': opts['payment_filter'], 'forecast_status': opts['forecast_status'],
    }
    for i, col in enumerate(view.column_specs):
        prefix = 'columns[%d]' % i
        payload[prefix + '[name]'] = col['name']
        payload[prefix + '[data]'] = col['name']
        payload[prefix + '[searchable]'] = str(col['searchable']).lower()
        payload[prefix + '[orderable]'] = str(col['orderable']).lower()
        payload[prefix + '[search][value]'] = ''
    for i, (column, direction) in enumerate(view.fix_initial_order(view.get_initial_order(request))):
        payload['order[%d][column]' % i] = str(column)
        payload['order[%d][dir]' % i] = direction
    request = factory.post('/order/list/export/', payload)
    request.user = user
    request._dont_enforce_csrf_checks = True
    return request


def baseline_export(request):
    """Previous export implementation (before projection/batch optimization)."""
    view = OrderDataTableListView()
    view.setup(request)
    view.initialize(request)
    columns = selected_export_columns(view, request.user, request.POST)
    params = validated_parameters(view, request.POST)
    qs = view.get_initial_queryset(request)
    if getattr(view, 'payment_filter_error', ''):
        raise CommandError(view.payment_filter_error)
    view.disable_queryset_optimization_only = True
    qs = view.optimize_queryset(qs)
    qs = qs.select_related(
        'item__brand', 'item__purchase_group', 'item_trade__brand',
        'item_trade__purchase_group', 'qi__quotation__customer_party_id',
        'customer_party_id', 'last_work_flow', 'currency', 'creator_user',
        'trade_user',
    ).prefetch_related('delay_reason')
    qs = view.prepare_queryset(params, qs)
    def rows():
        objects = qs.iterator(chunk_size=BATCH_SIZE)
        try:
            while True:
                batch = list(islice(objects, BATCH_SIZE))
                if not batch:
                    break
                for row in view.prepare_results(request, batch):
                    yield [plain_cell(row.get(col['name'])) for col in columns]
        finally:
            objects.close()
    return file_export(request.POST['export_format'],
                       [str(plain_cell(col['title'])) for col in columns], rows())


def measure(request, handler):
    stats = {'queries': 0, 'db_execute_ms': 0.0}
    def timing(execute, sql, params, many, context):
        started = perf_counter()
        try:
            return execute(sql, params, many, context)
        finally:
            stats['queries'] += 1
            stats['db_execute_ms'] += (perf_counter() - started) * 1000
    start = perf_counter()
    with connection.execute_wrapper(timing):
        response = handler(request)
        try:
            if response.status_code != 200:
                raise CommandError('Export returned HTTP %s; inspect server log.' % response.status_code)
            stats['response_bytes'] = sum(len(chunk) for chunk in response.streaming_content)
        finally:
            response.close()
    stats['total_ms'] = round((perf_counter() - start) * 1000, 3)
    stats['db_execute_ms'] = round(stats['db_execute_ms'], 3)
    return stats


class Command(BaseCommand):
    help = 'Benchmark full filtered order export as a real user, without retaining any output.'

    def add_arguments(self, parser):
        parser.add_argument('--user-id', type=int, required=True)
        parser.add_argument('--q', default='active')
        parser.add_argument('--search', default='')
        parser.add_argument('--columns', default='order_number,quantity')
        parser.add_argument('--format', choices=('excel', 'csv'), default='excel')
        parser.add_argument('--payment-filter', default='')
        parser.add_argument('--forecast-status', default='')
        parser.add_argument('--repeat', type=int, default=3)
        parser.add_argument('--compare-baseline', action='store_true')

    def handle(self, *args, **opts):
        if not 1 <= opts['repeat'] <= 10:
            raise CommandError('--repeat must be between 1 and 10')
        try:
            user = get_user_model().objects.get(pk=opts['user_id'])
        except get_user_model().DoesNotExist:
            raise CommandError('User not found') from None
        if not user.is_active:
            raise CommandError('User is inactive')
        handlers = {'optimized': order_datatable_export}
        if opts['compare_baseline']:
            handlers['baseline'] = baseline_export
        results = {name: [] for name in handlers}
        # Alternate order to reduce cache bias. Request setup is outside timing.
        for i in range(opts['repeat']):
            names = list(handlers)
            if i % 2:
                names.reverse()
            for name in names:
                request = make_request(user, opts)
                results[name].append(measure(request, handlers[name]))
        output = {
            'scope': 'direct export view + queryset + rendering + file consumption; no HTTP middleware',
            'sql_timing': 'execute/executemany wall time; excludes fetch time',
            'vendor': connection.vendor, 'format': opts['format'],
            'columns': opts['columns'], 'repeat': opts['repeat'],
            'results': {name: {
                'p50_ms': round(median(s['total_ms'] for s in samples), 3),
                'queries_p50': median(s['queries'] for s in samples),
                'samples': samples,
            } for name, samples in results.items()},
        }
        self.stdout.write(json.dumps(output, ensure_ascii=False, indent=2))
