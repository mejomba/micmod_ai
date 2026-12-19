"""Pure A1.3c provenance, declaration precedence and history roundtrip."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest import TestCase

from workflow.scheduling.configuration import Policy, StageTiming, calculate, validate_policy
from workflow.scheduling.coverage_values import (calendar_versions, calculated_status, restore_details,
    restore_forecast, validate_calendar_version_map, with_calendar_coverage)
from workflow.scheduling.engine import Calendar, Component, CoverageProfile, LinkedCalendar, SchedulingError
from workflow.scheduling.history_values import arrival_dates, fingerprint, json_value
from workflow.scheduling.registry import Binding, StageState
from order.scheduling_rules import Shipment, summarize_shipments


class CoverageValuesTests(TestCase):
    def setUp(self):
        self.now = datetime(2027, 1, 1, 9, tzinfo=timezone.utc)
        self.binding = Binding('demo', object, lambda _: None, lambda _: {}, {}, frozenset(('demo.a',)),
                              entry_stages=frozenset(('demo.a',)), targets=frozenset(('demo.a',)))
        self.linked = LinkedCalendar('UTC', coverage=CoverageProfile(51, 2, 'official'))
        self.versions = {'local': {'version_id': 51, 'version': 2}}
        self.policy = self.policy_for(self.linked)

    def policy_for(self, calendar):
        return validate_policy(Policy('demo', {'local': calendar},
            {'demo.a': StageTiming(Component(2, 'local'))}), self.binding)

    def forecast(self, policy=None, entered=True, now=None):
        now = now or self.now
        return calculate(policy or self.policy, self.binding, StageState('demo.a', now if entered else None),
                         {}, 'demo.a', 'exit', now)

    def result(self, *shipments, versions=None):
        result = dict(summarize_shipments(sum(s.quantity for s in shipments), shipments), shipments=list(shipments))
        return with_calendar_coverage(result, self.versions if versions is None else versions)

    def test_only_coverage_uncertainty_can_be_removed_for_declaration(self):
        result = self.forecast()
        self.assertEqual(result.status, 'provisional')
        self.assertEqual(result.status_without_coverage, 'estimated')
        self.assertEqual(calculated_status(result), 'provisional')
        self.assertEqual(calculated_status(result, declared=self.now), 'estimated')
        other = self.forecast(entered=False)
        self.assertEqual(other.status_without_coverage, 'provisional')
        self.assertEqual(calculated_status(other, declared=self.now), 'provisional')

    def test_declared_and_actual_evidence_priority_with_calculated_warnings(self):
        forecast = self.forecast()
        declared = self.now + timedelta(days=7)
        shipment = Shipment('declared', Decimal(1), calculated=forecast.estimated_at, declared=declared,
                            status=calculated_status(forecast, declared=declared), details=forecast)
        result = self.result(shipment)
        self.assertEqual(result['status'], 'estimated')
        self.assertEqual(result['complete_arrival'], declared)
        self.assertEqual(arrival_dates(result)['forecast_status'], 'declared')
        self.assertTrue(result['calendar_coverage']['warnings'])
        self.assertEqual({w['scope'] for w in result['calendar_coverage']['warnings']}, {'calculated'})
        actual = Shipment('received', Decimal(1), actual=self.now, status='actual', details=forecast)
        result = self.result(actual)
        self.assertEqual(arrival_dates(result)['actual_at'], self.now)
        self.assertEqual(result['calendar_coverage']['warnings'], [])
        mixed = self.result(shipment, actual, Shipment('pending', Decimal(1), calculated=forecast.estimated_at,
                                                       status=forecast.status, details=forecast))
        self.assertEqual(arrival_dates(mixed)['forecast_status'], 'provisional')
        self.assertIsNone(arrival_dates(mixed)['declared_at'])
        self.assertEqual({w['shipment'] for w in mixed['calendar_coverage']['warnings']}, {'declared', 'pending'})

    def test_guard_does_not_allow_estimated_for_warned_effective_calculation(self):
        forecast = self.forecast()
        shipment = Shipment('pending', Decimal(1), calculated=forecast.estimated_at,
                            status='estimated', details=forecast)
        result = self.result(shipment)
        self.assertEqual(result['status'], 'provisional')

    def test_incomplete_candidates_and_cancelled(self):
        forecast = self.forecast()
        missing = Shipment('ambiguous', Decimal(1), details=forecast)
        result = self.result(missing)
        self.assertIsNone(result['complete_arrival'])
        self.assertEqual(result['status'], 'incomplete')
        self.assertTrue(result['calendar_coverage']['warnings'])
        cancelled = with_calendar_coverage(dict(result, status='cancelled'), self.versions)
        self.assertEqual(cancelled['calendar_coverage']['warnings'], [])

    def test_legacy_shape_and_complete_linked_provenance(self):
        legacy = self.forecast(self.policy_for(Calendar('UTC')))
        shipment = Shipment('old', Decimal(1), calculated=legacy.estimated_at, status=legacy.status, details=legacy)
        raw = dict(summarize_shipments(1, [shipment]), shipments=[shipment])
        self.assertIs(with_calendar_coverage(raw, {}), raw)
        self.assertNotIn('calendar_coverage', json_value(raw))
        self.assertEqual(legacy.status_without_coverage, legacy.status)
        self.assertNotIn('status_without_coverage', json_value(legacy)['scenarios'][0])
        none = self.forecast(self.policy_for(LinkedCalendar('UTC', coverage=CoverageProfile(51, 2, 'none'))))
        result = self.result(Shipment('new', Decimal(1), calculated=none.estimated_at, status=none.status, details=none))
        self.assertEqual(result['calendar_coverage']['versions'], self.versions)
        self.assertEqual(result['calendar_coverage']['warnings'], [])

    def test_saved_route_roundtrip_and_intraday_fingerprint(self):
        forecast = self.forecast()
        data = json_value(forecast)
        decoded = restore_forecast(data)
        self.assertEqual(json_value(decoded), data)
        self.assertEqual(decoded.coverage_warnings, forecast.coverage_warnings)
        self.assertEqual(decoded.status_without_coverage, 'estimated')
        self.assertEqual(fingerprint(decoded, timezone.utc), fingerprint(forecast, timezone.utc))
        later = restore_forecast(json_value(self.forecast(now=self.now + timedelta(hours=1))))
        self.assertEqual(fingerprint(decoded, timezone.utc), fingerprint(later, timezone.utc))
        wrapped = restore_details({'packing_id': 7, 'forecast': data})
        self.assertEqual(wrapped['packing_id'], 7)
        self.assertEqual(json_value(wrapped['forecast']), data)
        self.assertEqual(json_value(restore_details(data)), data)

    def test_explicit_map_match_and_no_override(self):
        self.assertEqual(calendar_versions(self.policy), self.versions)
        self.assertEqual(validate_calendar_version_map(self.policy, self.versions), self.versions)
        for expected in ({}, {'local': {'version_id': 52, 'version': 2}},
                         {'local': {'version_id': 51, 'version': 2}, 'other': {}},
                         {'local': {'version_id': 51.0, 'version': 2}}, {'local': 51}):
            with self.assertRaises(SchedulingError):
                validate_calendar_version_map(self.policy, expected)
        self.assertEqual(calendar_versions(self.policy), self.versions)

    def test_mismatched_metadata_fails_closed(self):
        forecast = self.forecast()
        result = self.result(Shipment('x', Decimal(1), calculated=forecast.estimated_at,
                                      status=forecast.status, details=forecast))
        with self.assertRaises(SchedulingError):
            with_calendar_coverage(result, {'local': {'version_id': 52, 'version': 2}})
        with self.assertRaises(SchedulingError):
            with_calendar_coverage(result, {})
        with self.assertRaises(SchedulingError):
            with_calendar_coverage(dict(result, calendar_coverage=dict(
                result['calendar_coverage'], warnings=[dict(
                    result['calendar_coverage']['warnings'][0], version_id=52)])), self.versions)
