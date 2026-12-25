"""14A-P3: bounded read-only dashboard scenario matrix, no report payloads."""
import json
from io import StringIO
from itertools import product
from statistics import mean
from urllib.parse import urlencode

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from order.milestone_history import choices

TARGET_MS = 2000
KINDS = ('order', 'packing')
HORIZONS = (7, 14, 30)
GROUPINGS = ('day', 'week')


def scenarios(kind, horizon, grouping, milestones, lang):
    kinds = KINDS if kind == 'all' else (kind,)
    horizons = HORIZONS if horizon == 'all' else (int(horizon),)
    groupings = GROUPINGS if grouping == 'all' else (grouping,)
    for k, h, g in product(kinds, horizons, groupings):
        yield dict(kind=k, horizon=h, grouping=g, milestone=milestones[k], lang=lang)


def compact_sample(sample):
    """Allowlist existing numeric metrics and fixed JIT policy state."""
    jit = sample['jit_scope']
    return dict(
        total_ms=sample['total_ms'], db_ms=sample['db_ms'],
        queries=sample['queries'], response_bytes=sample['response_bytes'],
        template_ms=sample['phases']['template']['wall_ms'],
        cohort_rows={key: row['rows'] for key, row in sample['details'].items()},
        jit_scope={key: jit[key] for key in ('policy_enabled', 'before', 'effective')},
    )


def summarize(samples):
    first, *warm = samples
    times = [s['total_ms'] for s in warm]
    return dict(
        first_ms=first['total_ms'], warm_mean_ms=round(mean(times), 2),
        warm_max_ms=max(times), warm_within_target=all(t < TARGET_MS for t in times),
        scoped_jit_verified=all(
            s['jit_scope'] == dict(policy_enabled=True, before='on', effective='off')
            for s in samples),
        planned_nonempty=any(s['cohort_rows']['planned'] > 0 for s in samples),
        actual_nonempty=any(s['cohort_rows']['actual'] > 0 for s in samples),
    )


def run_scenario(username, criteria, repeat):
    stream = StringIO()
    try:
        # Keep the existing authenticated view, scope, limit and READ ONLY
        # transaction. Each scenario is a separate benchmark transaction.
        call_command('benchmark_scheduling_center', username=username,
                     report='dashboard', query=urlencode(criteria), repeat=repeat,
                     profile=True, profile_detail=True, stdout=stream)
    except CommandError as exc:
        # Distinguish an expected scope/cap rejection from a timed success.
        # Never copy exception messages or usernames into scenario output.
        status = {
            'User is not permitted to run the selected report.': 'permission_denied',
            'Report returned HTTP 400; narrow or correct filters.': 'http_400',
        }.get(str(exc))
        if status is None:
            raise
        return dict(status=status)
    raw = json.loads(stream.getvalue())['samples']
    if len(raw) != repeat:
        raise CommandError('Incomplete benchmark samples.')
    samples = [compact_sample(sample) for sample in raw]
    return dict(status='ok', samples=samples, **summarize(samples))


class Command(BaseCommand):
    help = 'Validate dashboard performance across a bounded scenario matrix on isolated PostgreSQL.'

    def add_arguments(self, parser):
        parser.add_argument('--username', required=True)
        parser.add_argument('--comparison-username')
        parser.add_argument('--kind', choices=('all', *KINDS), default='all')
        parser.add_argument('--horizon', choices=('all', '7', '14', '30'), default='all')
        parser.add_argument('--grouping', choices=('all', *GROUPINGS), default='all')
        parser.add_argument('--order-milestone', default='complete_receipt')
        parser.add_argument('--packing-milestone', default='complete_receipt')
        parser.add_argument('--lang', choices=('en', 'fa'), default='en')
        parser.add_argument('--repeat', type=int, default=3)

    def handle(self, *args, **options):
        repeat = options['repeat']
        if not 2 <= repeat <= 5:
            raise CommandError('Repeat must be 2–5 for the matrix.')
        primary, comparison = options['username'], options['comparison_username']
        if comparison is not None and comparison == primary:
            raise CommandError('Use distinct benchmark accounts.')
        milestones = {k: options[k + '_milestone'] for k in KINDS}
        selected = KINDS if options['kind'] == 'all' else (options['kind'],)
        for k in selected:
            if milestones[k] not in choices(k, False):
                raise CommandError('Milestone not permitted for selected document type.')
        criteria = list(scenarios(options['kind'], options['horizon'], options['grouping'],
                                  milestones, options['lang']))
        accounts = [('primary', primary)]
        if comparison is not None:
            accounts.append(('comparison', comparison))
        rows = []
        for label, username in accounts:
            for case in criteria:
                rows.append(dict(account=label, **case,
                                 **run_scenario(username, case, repeat)))
        ok = [row for row in rows if row['status'] == 'ok']
        # A partial/denied/empty matrix is not a full acceptance verdict.
        result = dict(target_ms=TARGET_MS, target_applies_to='repeats_after_first',
                      first_request_gate='deferred', scenarios=rows,
                      summary=dict(
                          scenarios=len(rows), completed=len(ok),
                          permission_denied=sum(r['status'] == 'permission_denied' for r in rows),
                          http_400=sum(r['status'] == 'http_400' for r in rows),
                          warm_target_met=sum(r['warm_within_target'] for r in ok),
                          scoped_jit_verified=sum(r['scoped_jit_verified'] for r in ok),
                          planned_nonempty=sum(r['planned_nonempty'] for r in ok),
                          actual_nonempty=sum(r['actual_nonempty'] for r in ok)))
        self.stdout.write(json.dumps(result, ensure_ascii=False))
