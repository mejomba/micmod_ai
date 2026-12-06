"""Transaction-local PostgreSQL JIT policy for eagerly evaluated dashboard reads."""
from contextlib import contextmanager

from django.conf import settings
from django.db import DEFAULT_DB_ALIAS, connections, transaction


@contextmanager
def dashboard_jit_scope(using=DEFAULT_DB_ALIAS):
    """Disable JIT only within this scope; preserve the caller's GUC on exit.

    Enter a real atomic block (savepoint when nested). SET LOCAL alone would
    leak into an enclosing transaction on successful savepoint release.
    Restore on success; on exceptions or a rollback-marked block let
    PostgreSQL restore settings via rollback. Never issue cleanup SQL in a
    broken transaction. All report queries/iteration must finish in the scope.
    """
    enabled = getattr(settings, 'SCHEDULING_DASHBOARD_DISABLE_JIT', True)
    state = dict(policy_enabled=bool(enabled), before=None, effective=None)
    if not enabled:
        yield state
        return
    connection = connections[using]
    if connection.vendor != 'postgresql':
        yield state
        return

    with transaction.atomic(using=using):
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_setting('jit', true)")
            previous = cursor.fetchone()[0]
            state['before'] = previous
            if previous is not None and previous != 'off':
                cursor.execute("SELECT set_config('jit', %s, true)", ['off'])
            state['effective'] = 'off' if previous is not None else None
        # A body exception must escape atomic so rollback restores the GUC.
        # On normal exit, explicitly restore even inside an outer transaction.
        yield state
        if previous is not None and not connection.needs_rollback:
            with connection.cursor() as cursor:
                cursor.execute("SELECT set_config('jit', %s, true)", [previous])
