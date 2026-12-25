"""CLI matrix composition and safe acceptance summaries (no DB required)."""
import json
from io import StringIO
from unittest.mock import patch
from urllib.parse import parse_qs

from django.core.management.base import CommandError
from django.test import SimpleTestCase

from .management.commands import benchmark_scheduling_matrix as matrix


def sample(ms, planned=0, actual=0, before='on'):
    return dict(total_ms=ms, db_ms=20, queries=23, response_bytes=1234,
                phases={'template': {'wall_ms': 100}},
                details={'planned': {'rows': planned}, 'actual': {'rows': actual},
                         'live_gio_ready': {'rows': 1}},
                jit_scope=dict(policy_enabled=True, before=before, effective='off'),
                private_payload='not for output')


class SchedulingMatrixTests(SimpleTestCase):
    def invoke(self, *args):
        stream = StringIO()
        command = matrix.Command(stdout=stream)
        parser = command.create_parser('manage.py', 'benchmark_scheduling_matrix')
        command.handle(**vars(parser.parse_args(args)))
        return json.loads(stream.getvalue())

    def test_default_matrix_covers_both_kinds_horizons_and_groupings(self):
        cases = list(matrix.scenarios('all', 'all', 'all',
                                      {'order': 'complete_receipt', 'packing': 'shipping_entry'}, 'en'))
        self.assertEqual(len(cases), 12)
        self.assertEqual(len({(c['kind'], c['horizon'], c['grouping']) for c in cases}), 12)
        self.assertEqual({c['horizon'] for c in cases}, {7, 14, 30})
        self.assertEqual({c['grouping'] for c in cases}, {'day', 'week'})
        self.assertTrue(all(c['milestone'] == 'shipping_entry' for c in cases if c['kind'] == 'packing'))

    def test_matrix_calls_existing_benchmark_with_distinct_accounts(self):
        def benchmark(name, **kwargs):
            self.assertEqual(name, 'benchmark_scheduling_center')
            self.assertEqual(kwargs['report'], 'dashboard')
            self.assertTrue(kwargs['profile'] and kwargs['profile_detail'])
            self.assertEqual(kwargs['repeat'], 2)
            query = parse_qs(kwargs['query'])
            self.assertEqual(query['kind'], ['order'])
            self.assertEqual(query['horizon'], ['7'])
            self.assertEqual(query['grouping'], ['week'])
            kwargs['stdout'].write(json.dumps({'samples': [sample(3000), sample(400, 1, 2)]}))
        with patch.object(matrix, 'call_command', side_effect=benchmark) as called:
            result = self.invoke('--username', 'private_a', '--comparison-username', 'private_b',
                                 '--kind', 'order', '--horizon', '7', '--grouping', 'week', '--repeat', '2')
        self.assertEqual([c.kwargs['username'] for c in called.call_args_list], ['private_a', 'private_b'])
        self.assertEqual(result['summary']['completed'], 2)
        self.assertEqual(result['summary']['warm_target_met'], 2)
        self.assertEqual(result['summary']['scoped_jit_verified'], 2)
        self.assertEqual(result['summary']['planned_nonempty'], 2)
        self.assertEqual(result['summary']['actual_nonempty'], 2)
        self.assertEqual(result['first_request_gate'], 'deferred')
        self.assertEqual(result['scenarios'][0]['first_ms'], 3000)
        self.assertEqual(result['scenarios'][0]['warm_max_ms'], 400)
        self.assertNotIn('private_', json.dumps(result))
        self.assertNotIn('not for output', json.dumps(result))

    def test_warm_target_is_strict_and_jit_already_off_is_not_verification(self):
        result = matrix.summarize([matrix.compact_sample(s) for s in
                                   (sample(9000), sample(100, before='off'), sample(2000))])
        self.assertEqual(result['warm_mean_ms'], 1050)
        self.assertEqual(result['warm_max_ms'], 2000)
        self.assertFalse(result['warm_within_target'])
        self.assertFalse(result['scoped_jit_verified'])
        self.assertFalse(result['planned_nonempty'])
        self.assertFalse(result['actual_nonempty'])

    def test_expected_rejections_are_not_successes(self):
        for message, status in (
            ('User is not permitted to run the selected report.', 'permission_denied'),
            ('Report returned HTTP 400; narrow or correct filters.', 'http_400'),
        ):
            with self.subTest(status=status):
                with patch.object(matrix, 'call_command', side_effect=CommandError(message)):
                    result = self.invoke('--username', 'private_a', '--kind', 'packing',
                                         '--horizon', '7', '--grouping', 'day')
                self.assertEqual(result['summary']['completed'], 0)
                self.assertEqual(result['summary']['warm_target_met'], 0)
                self.assertEqual(result['summary'][status], 1)
                self.assertEqual(result['scenarios'][0]['status'], status)
                self.assertNotIn('samples', result['scenarios'][0])
                self.assertNotIn(message, json.dumps(result))

    def test_invalid_inputs_fail_before_running_report(self):
        with patch.object(matrix, 'call_command') as called:
            for args in (
                ('--username', 'a', '--repeat', '1'),
                ('--username', 'a', '--repeat', '6'),
                ('--username', 'a', '--comparison-username', 'a'),
                ('--username', 'a', '--kind', 'packing', '--packing-milestone', 'not-a-target'),
            ):
                with self.subTest(args=args), self.assertRaises(CommandError):
                    self.invoke(*args)
            called.assert_not_called()

    def test_unexpected_error_is_not_silently_marked_as_rejection(self):
        with patch.object(matrix, 'call_command', side_effect=CommandError('unexpected')):
            with self.assertRaisesMessage(CommandError, 'unexpected'):
                self.invoke('--username', 'a', '--kind', 'order', '--horizon', '7', '--grouping', 'day')

    def test_incomplete_sample_set_fails(self):
        def benchmark(name, **kwargs):
            kwargs['stdout'].write(json.dumps({'samples': [sample(500)]}))
        with patch.object(matrix, 'call_command', side_effect=benchmark):
            with self.assertRaisesMessage(CommandError, 'Incomplete benchmark samples.'):
                self.invoke('--username', 'a', '--kind', 'order', '--horizon', '7',
                            '--grouping', 'day', '--repeat', '2')
