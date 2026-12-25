"""CLI-only diagnostics for streamed dashboard cohorts; never log SQL or rows."""
from contextlib import contextmanager
from contextvars import ContextVar
from time import perf_counter
from unittest.mock import patch

from .scheduling_profile import current_phase

_state = ContextVar('scheduling_detail', default=None)
_iterating = ContextVar('scheduling_detail_iterating', default=False)
_compiling = ContextVar('scheduling_detail_compiling', default=False)


def _row():
    state = _state.get()
    name = current_phase()
    if state is None or not name or not (name in ('planned', 'actual') or name.startswith('live_')):
        return None
    return state['metrics'].setdefault(name, dict(
        build_ms=0.0, iteration_ms=0.0, compile_ms=0.0, execute_ms=0.0,
        fetch_ms=0.0, rows=0, compile_calls=0, execute_calls=0,
        fetch_calls=0, sql_bytes=0, parameter_count=0))


@contextmanager
def detail_span(key):
    row = _row()
    if row is None:
        yield
        return
    start = perf_counter()
    try:
        yield
    finally:
        row[key] += (perf_counter() - start) * 1000


def timed_iterator(iterator):
    """Time raw ORM iteration (including the terminal next), not consumer work."""
    row = _row()
    if row is None:
        yield from iterator
        return
    try:
        while True:
            token = _iterating.set(True)
            start = perf_counter()
            try:
                value = next(iterator)
            except StopIteration:
                return
            finally:
                row['iteration_ms'] += (perf_counter() - start) * 1000
                _iterating.reset(token)
            row['rows'] += 1
            yield value
    finally:
        close = getattr(iterator, 'close', None)
        if close is not None:
            close()


def record_jit_scope(values):
    state = _state.get()
    if state is not None:
        state['jit_scope'] = dict(values)


def record_execute(seconds, sql, params, many):
    if not _iterating.get():
        return
    row = _row()
    if row is None:
        return
    row['execute_ms'] += seconds * 1000
    row['execute_calls'] += 1
    if isinstance(sql, str):
        row['sql_bytes'] += len(sql.encode('utf-8'))
    if isinstance(params, (tuple, list, dict)):
        row['parameter_count'] += len(params)
    state = _state.get()
    # Keep only the first real SELECT per cohort, transiently and only on
    # explicit EXPLAIN runs. No interpolation, serialization or public output.
    if state['capture'] and row['execute_calls'] == 1 and not many and isinstance(sql, str) and sql.lstrip().upper().startswith('SELECT '):
        state['selects'][current_phase()] = (sql, params)


@contextmanager
def detail_run(capture=False):
    """Patch Django 4.2 SELECT compiler and cursor fetch only in the CLI scope.

    ContextVars gate recording; patches and captured SQL are released on exit.
    Outermost as_sql includes nested correlated subqueries exactly once.
    """
    from django.db.models.sql.compiler import SQLCompiler
    from django.db.backends.utils import CursorWrapper

    state = dict(metrics={}, selects={}, capture=capture, jit_scope=None)
    original_compile = SQLCompiler.as_sql
    original_getattr = CursorWrapper.__getattr__

    def compile_sql(compiler, *args, **kwargs):
        row = _row() if _iterating.get() else None
        if row is None or _compiling.get():
            return original_compile(compiler, *args, **kwargs)
        token = _compiling.set(True)
        start = perf_counter()
        try:
            return original_compile(compiler, *args, **kwargs)
        finally:
            row['compile_ms'] += (perf_counter() - start) * 1000
            row['compile_calls'] += 1
            _compiling.reset(token)

    def cursor_getattr(cursor, name):
        method = original_getattr(cursor, name)
        row = _row() if _iterating.get() and name in ('fetchone', 'fetchmany', 'fetchall') else None
        if row is None:
            return method

        def fetch(*args, **kwargs):
            start = perf_counter()
            try:
                return method(*args, **kwargs)
            finally:
                row['fetch_ms'] += (perf_counter() - start) * 1000
                row['fetch_calls'] += 1
        return fetch

    token = _state.set(state)
    try:
        with patch.object(SQLCompiler, 'as_sql', compile_sql), patch.object(CursorWrapper, '__getattr__', cursor_getattr):
            yield state
    finally:
        state['selects'].clear()
        _state.reset(token)


def detail_summary(state, phases):
    result = {}
    for name, row in state['metrics'].items():
        values = dict(row)
        values['orm_other_ms'] = max(0, row['iteration_ms'] - row['compile_ms'] - row['execute_ms'] - row['fetch_ms'])
        values['aggregation_other_ms'] = max(0, phases[name]['wall_ms'] - row['iteration_ms'] - row['build_ms'])
        result[name] = {key: round(value, 2) if key.endswith('_ms') else value
                        for key, value in values.items()}
    return result


def summarize_plan(payload):
    """Allowlist only numeric structural metrics, never identifiers or predicates."""
    root = payload[0]
    plan = root['Plan']
    nodes = [plan]
    node_count = subplan_count = 0
    while nodes:
        node = nodes.pop()
        node_count += 1
        subplan_count += int(node.get('Parent Relationship') in ('SubPlan', 'InitPlan'))
        nodes.extend(node.get('Plans', ()))
    return dict(node_count=node_count, subplan_count=subplan_count,
                estimated_rows=plan['Plan Rows'], estimated_width=plan['Plan Width'],
                startup_cost=plan['Startup Cost'], total_cost=plan['Total Cost'],
                jit='JIT' in root)


def explain_summary(state, connection):
    """Estimated plans only; run after last measured response, on default DB."""
    import json
    from django.db import DatabaseError, transaction

    result = {}
    for name, (sql, params) in state['selects'].items():
        if state['metrics'][name]['execute_calls'] != 1:
            continue
        start = perf_counter()
        try:
            with transaction.atomic(using=connection.alias):
                with connection.cursor() as cursor:
                    cursor.execute('EXPLAIN (FORMAT JSON, ANALYZE FALSE) ' + sql, params)
                    payload = cursor.fetchone()[0]
                result[name] = summarize_plan(json.loads(payload) if isinstance(payload, str) else payload)
        except (DatabaseError, KeyError, TypeError, ValueError, IndexError):
            # Savepoint rolls back any failed EXPLAIN, never expose SQL/error text.
            result[name] = {'unavailable': True}
        result[name]['explain_wall_ms'] = round((perf_counter() - start) * 1000, 2)
    return result
