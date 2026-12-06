"""Opt-in command-local wall/SQL execute timings, without data or SQL logging."""
from contextlib import contextmanager
from contextvars import ContextVar
from time import perf_counter

_active = ContextVar('scheduling_profile',default=None)
_current = ContextVar('scheduling_profile_phase',default=None)


@contextmanager
def profile_run():
    """Each benchmark sample gets isolated metrics; reset even on failure."""
    stats = {}
    token = _active.set(stats)
    current = _current.set(None)
    try:
        yield stats
    finally:
        _current.reset(current)
        _active.reset(token)


@contextmanager
def phase(name):
    stats = _active.get()
    if stats is None:
        yield
        return
    row = stats.setdefault(name,{'wall_ms':0.0,'db_ms':0.0,'queries':0})
    token = _current.set(name)
    start = perf_counter()
    try:
        yield
    finally:
        row['wall_ms'] += (perf_counter()-start)*1000
        _current.reset(token)


def current_phase():
    return _current.get()


def record_query(seconds):
    stats,name = _active.get(),_current.get()
    if stats is not None and name is not None:
        row = stats[name]
        row['db_ms'] += seconds*1000
        row['queries'] += 1


def profile_summary(stats):
    return {name:{key:round(value,2) if key!='queries' else value
                  for key,value in row.items()} for name,row in stats.items()}
