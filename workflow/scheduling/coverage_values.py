"""Versioned, calculation-only calendar provenance. No Django or writes."""
from datetime import date, datetime
from .configuration import ForecastResult, Scenario, CoverageScenario
from .engine import (Component, Step, CoverageStep, CoverageWarning, LinkedCalendar,
                     SchedulingError)
from .history_values import json_value

SCHEMA = 1


def calendar_versions(compiled):
    """Exact active local-code map. It describes policy configuration, not actual evidence."""
    return {code: {'version_id': cal.coverage.version_id, 'version': cal.coverage.version}
            for code, cal in sorted(compiled.calendars.items()) if isinstance(cal, LinkedCalendar)}


def validate_calendar_version_map(compiled, expected):
    """Guard for a future explicit pin/preview. Never change the compiled policy.

    A caller must first select a compatible, materialized policy; no latest,
    implicit partial override, legacy replacement or registry lookup here.
    """
    actual = calendar_versions(compiled)
    if (not isinstance(expected, dict) or set(expected) != set(actual) or
            any(not isinstance(value, dict) or set(value) != {'version_id', 'version'} or
                any(type(n) is not int or n <= 0 for n in value.values())
                for value in expected.values()) or actual != expected):
        raise SchedulingError('Requested calendar versions do not match the materialized policy')
    return actual


def calculated_status(forecast, *, declared=None):
    """A missing holiday dataset qualifies a calculation, not a declaration.

    Other reasons for provisional (elapsed/assumptions/overdue) remain.
    """
    if forecast is None:
        return 'incomplete'
    return getattr(forecast, 'status_without_coverage', forecast.status) if declared is not None else forecast.status


def _value(obj, name, default=None):
    return obj.get(name, default) if isinstance(obj, dict) else getattr(obj, name, default)


def shipment_forecast(shipment):
    details = _value(shipment, 'details')
    if isinstance(details, dict):
        return details.get('forecast') if 'forecast' in details else (
            details if 'scenarios' in details else None)
    return details


def _aware(value):
    if value is None:
        return None
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise SchedulingError('Serialized forecast requires timezone-aware timestamps')
    return value


def restore_forecast(forecast):
    """Rehydrate ONLY our saved linked-forecast shape, for first-event reuse.

    Restore day-level predicted timestamp semantics for fingerprinting and
    typed step/anchor persistence. Do not recalculate anything from live data.
    """
    if forecast is None or isinstance(forecast, ForecastResult):
        return forecast
    try:
        scenarios = []
        for scenario in forecast['scenarios']:
            routes = []
            for end, steps in scenario['routes']:
                restored = []
                for step in steps:
                    args = (step['stage'], _aware(step['start']), _aware(step['end']),
                            tuple(Component(**c) for c in step['components']),
                            tuple(Component(**c) for c in step['remaining']), step['overdue'])
                    warnings = tuple(CoverageWarning(**dict(w, range_start=date.fromisoformat(w['range_start']),
                                                             range_end=date.fromisoformat(w['range_end'])))
                                     for w in step.get('coverage_warnings', ()))
                    restored.append(CoverageStep(*args, warnings) if warnings else Step(*args))
                routes.append((_aware(end), tuple(restored)))
            args = (scenario['context'], tuple(scenario['assumptions']), _aware(scenario['estimated_at']),
                    tuple(routes), scenario['applied_rules'], scenario['status'])
            scenarios.append(CoverageScenario(*args, scenario['status_without_coverage'])
                             if 'status_without_coverage' in scenario else Scenario(*args))
        return ForecastResult(forecast['source_stage'], forecast['target_stage'], forecast['target_event'],
                              forecast['status'], _aware(forecast['estimated_at']), tuple(scenarios))
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise SchedulingError('Invalid saved linked forecast') from exc


def restore_details(details):
    """Preserve the wrapper's packing/evidence metadata, if present."""
    if isinstance(details, dict) and 'forecast' in details:
        return dict(details, forecast=restore_forecast(details['forecast']))
    if isinstance(details, dict) and 'scenarios' in details:
        return restore_forecast(details)
    return details


def _warnings(shipments):
    warnings = []
    for shipment in shipments:
        # A receipt is a fact. Do not label its evidence with obsolete
        # calculated calendar uncertainty, even when another portion is pending.
        if _value(shipment, 'actual') is not None:
            continue
        forecast = shipment_forecast(shipment)
        if forecast is None:
            continue
        forecast = restore_forecast(forecast)
        for warning in forecast.coverage_warnings:
            warnings.append(dict(json_value(warning), shipment=_value(shipment, 'key'),
                                 scope='calculated'))
    return warnings


def with_calendar_coverage(result, versions, *, candidate_warnings=None):
    """Attach metadata only to linked results (including complete coverage).

    The optional candidate warnings preserve the reasons for an earliest
    selection's uncertainty; the chosen shipment may differ from a warned one.
    """
    existing = result.get('calendar_coverage')
    if not versions:
        if existing is not None:
            raise SchedulingError('Unexpected calendar coverage on a Legacy policy')
        return result
    if existing is not None:
        if (not isinstance(existing, dict) or existing.get('schema') != SCHEMA or
                existing.get('versions') != versions or not isinstance(existing.get('warnings'), list)):
            raise SchedulingError('Calendar coverage does not match the selected policy')
        if candidate_warnings is None:
            candidate_warnings = existing['warnings']
    warnings = (_warnings(result.get('shipments', ())) if candidate_warnings is None
                else list(candidate_warnings))
    if result.get('status') in ('actual', 'cancelled'):
        warnings = []
    for warning in warnings:
        version = versions.get(warning['calendar'])
        if (version is None or warning['version_id'] != version['version_id'] or
                warning['version'] != version['version'] or warning['scope'] != 'calculated'):
            raise SchedulingError('Warning refers to a different calendar version')
    updated = dict(result, calendar_coverage={'schema': SCHEMA, 'versions': versions, 'warnings': warnings})
    # Defensive aggregation: a unique calculated effective date must not be
    # marked estimated when one of the contributing calculated portions warns.
    # Never downgrade a declaration or actual because its alternate route warns.
    calculated_keys = {_value(s, 'key') for s in result.get('shipments', ())
                       if _value(s, 'actual') is None and _value(s, 'declared') is None
                       and _value(s, 'calculated') is not None}
    if (updated.get('status') == 'estimated' and updated.get('complete_arrival') is not None
            and any(w['shipment'] in calculated_keys for w in warnings)):
        updated['status'] = 'provisional'
    return updated
