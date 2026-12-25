"""A1.3b: pure engine coverage; no Django, DB, network or operational models."""
from datetime import date, datetime, timedelta, timezone
from unittest import TestCase
from zoneinfo import ZoneInfo

from workflow.scheduling.configuration import Policy, StageTiming, calculate, validate_policy
from workflow.scheduling.engine import (Calendar, Component, CoverageProfile, CoverageRange, Edge,
    LinkedCalendar, Rule, SchedulingError, Step, forecast_route)
from workflow.scheduling.history_values import fingerprint, json_value
from workflow.scheduling.registry import Binding, ContextField, StageState


def day(n):
    return date(2027, 1, n)


def at(n):
    return datetime(2027, 1, n, 9, tzinfo=timezone.utc)


def coverage(start, end, status='complete'):
    return CoverageRange(day(start), day(end), status)


def linked(*ranges, zone='UTC', weekdays=range(7), exceptions=None, mode='official', version_id=51):
    return LinkedCalendar(zone, frozenset(weekdays), exceptions or {},
                          coverage=CoverageProfile(version_id, 2, mode, ranges))


class CalendarCoverageTests(TestCase):
    def calculate(self, calendars, timings, *, start='a', target='a', edges=(), mode='alternatives',
                  entered=None, now=None, event='exit', context=None, unknown=None, cancelled=False):
        now = now or at(1)
        fields = {'lead': ContextField('number', 'Lead')}
        binding = Binding('demo', object, lambda _: None, lambda _: {}, fields,
                          frozenset(timings), edges, frozenset((start,)), frozenset((target,)))
        policy = validate_policy(Policy('demo', calendars, timings, unknown=unknown or {},
                                        route_mode=mode), binding)
        return calculate(policy, binding, StageState(start, entered or now, cancelled),
                         {'lead': None} if context is None else context, target, event, now)

    def test_exact_bounds_and_disjoint_missing_ranges(self):
        profile = CoverageProfile(1, 1, 'official', (
            coverage(2, 3), coverage(5, 6, 'partial'), coverage(7, 7), coverage(9, 9, 'partial')))
        self.assertEqual(profile.gaps(day(1), day(10)), (
            ('partial', day(5), day(9), 3), ('unknown', day(4), day(10), 3)))
        self.assertEqual(profile.gaps(day(1), day(3)), ())
        self.assertEqual(profile.gaps(day(4), day(4)), ())
        self.assertEqual(profile.gaps(day(7), day(3)), ())
        self.assertEqual(profile.gaps(day(3), day(4)), (('unknown', day(4), day(4), 1),))
        # Date.max must not overflow when the end is included.
        self.assertEqual(profile.gaps(date(9999, 12, 30), date.max),
                         (('unknown', date.max, date.max, 1),))

    def test_full_and_none_do_not_warn_unknown_and_partial_do(self):
        for cal, expected in (
                (linked(coverage(2, 3)), 'estimated'),
                (linked(mode='none'), 'estimated'),
                (linked(), 'provisional'),
                (linked(coverage(2, 3, 'partial')), 'provisional')):
            result = self.calculate({'x': cal}, {'a': StageTiming(Component(2, 'x'))})
            self.assertEqual(result.estimated_at, at(3))
            self.assertEqual(result.status, expected)
            self.assertEqual(bool(result.coverage_warnings), expected == 'provisional')
            self.assertEqual(result.scenarios[0].status, expected)

    def test_skipped_holiday_is_visited_even_when_endpoint_complete(self):
        # Jan 2 is a known closure, but its official coverage is partial.
        cal = linked(coverage(2, 2, 'partial'), coverage(3, 3),
                     exceptions={day(2): False})
        result = self.calculate({'cn': cal}, {'a': StageTiming(Component(1, 'cn'))})
        self.assertEqual(result.estimated_at, at(3))
        self.assertEqual(result.status, 'provisional')
        warning = next(w for w in result.coverage_warnings if w['operation'] == 'remaining_add')
        self.assertEqual((warning['calendar'], warning['version_id'], warning['version'],
                          warning['range_start'], warning['range_end'], warning['affected_days'],
                          warning['stage'], warning['component_index'], warning['scenario_index'],
                          warning['route_index']),
                         ('cn', 51, 2, day(2), day(2), 1, 'a', 0, 0, 0))
        self.assertEqual(warning['coverage_status'], 'partial')

    def test_override_and_weekly_fallback_do_not_invent_full_coverage(self):
        cal = linked(exceptions={day(2): True}, weekdays={0})
        result = self.calculate({'x': cal}, {'a': StageTiming(Component(1, 'x'))})
        self.assertEqual(result.estimated_at, at(2))  # Saturday makeup
        self.assertEqual(result.status, 'provisional')
        self.assertTrue(all(w['coverage_status'] == 'unknown' for w in result.coverage_warnings))

    def test_zero_skipped_unused_and_target_entry_are_independent(self):
        cals = {'legacy': Calendar('UTC'), 'unknown': linked()}
        rules = (Rule('skip', {}, {'operation': 'skip_stage'}),)
        for timings, event in (
                ({'a': StageTiming(Component(0, 'unknown'))}, 'exit'),
                ({'a': StageTiming(Component(9, 'unknown'), rules)}, 'exit'),
                ({'a': StageTiming(Component(9, 'unknown'))}, 'entry'),
                ({'a': StageTiming(Component(1, 'legacy'))}, 'exit')):
            result = self.calculate(cals, timings, event=event)
            self.assertEqual(result.status, 'estimated')
            self.assertEqual(result.coverage_warnings, ())
        end, steps = forecast_route(('a',), {'a': (Component(0, 'unknown'),)},
                                    cals, at(20), entered_at=at(1))
        self.assertEqual(end, at(20))
        self.assertFalse(hasattr(steps[0], 'coverage_warnings'))

    def test_elapsed_coverage_when_remaining_fully_covered(self):
        cal = linked(coverage(4, 10))
        result = self.calculate({'x': cal}, {'a': StageTiming(Component(5, 'x'))},
                                now=at(4), entered=at(1))
        self.assertEqual(result.estimated_at, at(6))
        step = result.scenarios[0].routes[0][1][0]
        self.assertEqual(step.remaining, (Component(2, 'x'),))
        self.assertEqual(result.status, 'provisional')
        warnings = result.coverage_warnings
        self.assertEqual({w['operation'] for w in warnings}, {'nominal_add', 'elapsed'})
        self.assertTrue(all((w['range_start'], w['range_end'], w['affected_days']) ==
                            (day(2), day(3), 2) for w in warnings))

    def test_restart_only_checks_forward_duration(self):
        cal = linked(coverage(6, 8))
        result = self.calculate({'x': cal}, {'a': StageTiming(Component(3, 'x'), strategy='restart')},
                                now=at(5), entered=at(1))
        self.assertEqual(result.estimated_at, at(8))
        self.assertEqual(result.coverage_warnings, ())
        # Existing restart status convention remains unchanged.
        self.assertEqual(result.status, 'provisional')

    def test_overdue_extension_has_own_component_and_calendar(self):
        cal = linked(coverage(2, 4))
        end, steps = forecast_route(('a',), {'a': (Component(1, 'legacy'),)},
            {'legacy': Calendar('UTC'), 'extra': cal}, at(4), at(1),
            overdue_days={'a': Component(2, 'extra')})
        self.assertEqual(end, at(6))
        self.assertTrue(steps[0].overdue)
        warning, = steps[0].coverage_warnings
        self.assertEqual((warning.operation, warning.component_index, warning.calendar,
                          warning.range_start, warning.range_end, warning.affected_days),
                         ('overdue_add', 1, 'extra', day(5), day(6), 2))

    def test_mixed_components_and_local_timezone_boundary(self):
        cals = {'legacy': Calendar('UTC'),
                'china': linked(coverage(3, 3), zone='Asia/Shanghai', version_id=99)}
        start = datetime(2027, 1, 1, 20, tzinfo=timezone.utc)
        rules = (Rule('extra', {}, {'operation': 'add_duration', 'value': 1, 'calendar': 'china'}),)
        result = self.calculate(cals, {'a': StageTiming(Component(1, 'legacy'), rules)}, now=start)
        # At completion of the legacy component the Chinese date is Jan 3.
        # The next local calendar day (Jan 4), not Jan 3, is visited.
        self.assertEqual(result.estimated_at.astimezone(timezone.utc), start + timedelta(days=2))
        self.assertEqual(result.estimated_at.date(), day(4))
        self.assertEqual(result.status, 'provisional')
        self.assertTrue(all((w['component_index'], w['calendar'], w['version_id'],
                             w['range_start'], w['range_end']) ==
                            (1, 'china', 99, day(4), day(4)) for w in result.coverage_warnings))

    def test_dst_leap_and_year_boundary(self):
        ny = linked(CoverageRange(date(2027, 3, 14), date(2027, 3, 14), 'complete'),
                    zone='America/New_York')
        start = datetime(2027, 3, 13, 9, tzinfo=ZoneInfo('America/New_York'))
        end, steps = forecast_route(('a',), {'a': (Component(1, 'ny'),)}, {'ny': ny}, start)
        self.assertEqual((end.date(), end.hour), (date(2027, 3, 14), 9))
        self.assertEqual(end.astimezone(timezone.utc) - start.astimezone(timezone.utc), timedelta(hours=23))
        self.assertFalse(hasattr(steps[0], 'coverage_warnings'))
        c = linked(CoverageRange(date(2028, 1, 1), date(2028, 2, 29), 'complete'))
        start = datetime(2027, 12, 31, 9, tzinfo=timezone.utc)
        end, steps = forecast_route(('a',), {'a': (Component(60, 'x'),)}, {'x': c}, start)
        self.assertEqual(end.date(), date(2028, 2, 29))
        self.assertFalse(hasattr(steps[0], 'coverage_warnings'))

    def test_parallel_alternatives_and_scenario_context(self):
        cals = {'good': Calendar('UTC'), 'bad': linked()}
        timings = {'a': StageTiming(Component(0, 'good')),
                   'b': StageTiming(Component(1, 'bad')), 'c': StageTiming(Component(2, 'good')),
                   'd': StageTiming(Component(1, 'good'))}
        edges = (Edge('a', 'b'), Edge('a', 'c'), Edge('b', 'd'), Edge('c', 'd'))
        for mode, status, expected in [('alternatives', 'incomplete', None),
                                       ('parallel', 'provisional', at(4))]:
            result = self.calculate(cals, timings, target='d', edges=edges, mode=mode)
            self.assertEqual((result.status, result.estimated_at), (status, expected))
            self.assertEqual({w['route_index'] for w in result.coverage_warnings}, {0})
            self.assertEqual({w['stage'] for w in result.coverage_warnings}, {'b'})
        rule = Rule('lead', {}, {'operation': 'add_field_duration', 'field': 'lead', 'calendar': 'bad'})
        result = self.calculate(cals, {'a': StageTiming(Component(0, 'good'), (rule,))},
            unknown={'lead': {'mode': 'USE_SCENARIOS', 'values': [0, 1]}})
        self.assertEqual(result.status, 'incomplete')
        self.assertIsNone(result.estimated_at)
        self.assertEqual({w['scenario_index'] for w in result.coverage_warnings}, {1})

    def test_cancelled_and_blocked_have_no_coverage(self):
        timings = {'a': StageTiming(Component(1, 'x'), (
            Rule('lead', {}, {'operation': 'add_field_duration', 'field': 'lead'}),))}
        for cancelled, status in ((True, 'cancelled'), (False, 'incomplete')):
            result = self.calculate({'x': linked()}, timings, cancelled=cancelled)
            self.assertEqual(result.status, status)
            self.assertIsNone(result.estimated_at)
            self.assertEqual(result.coverage_warnings, ())

    def test_legacy_serialization_and_fingerprint_are_exact(self):
        result = self.calculate({'x': Calendar('UTC')}, {'a': StageTiming(Component(1, 'x'))})
        component = {'duration': 1, 'calendar': 'x'}
        expected = dict(source_stage='a', target_stage='a', target_event='exit',
                        status='estimated', estimated_at=at(2),
                        scenarios=[dict(context={'lead': None}, assumptions=[], estimated_at=at(2),
                            routes=[(at(2), [dict(stage='a', start=at(1), end=at(2),
                                components=[component], remaining=[component], overdue=False)])],
                            applied_rules={'a': []}, status='estimated')])
        self.assertIs(type(result.scenarios[0].routes[0][1][0]), Step)
        self.assertEqual(json_value(result), json_value(expected))
        self.assertEqual(fingerprint(result, timezone.utc), fingerprint(expected, timezone.utc))
        self.assertEqual(result.coverage_warnings, ())

    def test_large_missing_range_is_bounded_and_deterministic(self):
        # Ten thousand days of missing coverage do not create ten thousand rows.
        cal = linked()
        end, steps = forecast_route(('a',), {'a': (Component(10000, 'x'),)}, {'x': cal}, at(1))
        self.assertEqual(end, at(1) + timedelta(days=10000))
        warning, = steps[0].coverage_warnings
        self.assertEqual(warning.affected_days, 10000)
        self.assertEqual(steps, forecast_route(('a',), {'a': (Component(10000, 'x'),)},
                                               {'x': cal}, at(1))[1])

    def test_malformed_snapshot_fails_closed(self):
        base = dict(schema=1, version_id=1, version=2, holiday_mode='official',
                    batches=[dict(start_date='2027-01-01', end_date='2027-01-02', completeness='complete')])
        self.assertEqual(CoverageProfile.from_snapshot(base).ranges, (coverage(1, 2),))
        for changes in (dict(version_id=None), dict(version=0), dict(schema=2),
                        dict(holiday_mode='none'), dict(batches=base['batches'] * 2),
                        dict(batches=[dict(start_date='2027-01-03', end_date='2027-01-01',
                                           completeness='complete')])):
            with self.assertRaises(SchedulingError):
                CoverageProfile.from_snapshot(dict(base, **changes))
