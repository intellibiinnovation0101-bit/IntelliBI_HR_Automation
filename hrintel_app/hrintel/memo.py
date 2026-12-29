"""
Speed without stale answers (29-Dec-2026).

1. of(c): what one request already read, kept on its database connection. The same question asked again inside the same
   request (the month's day records, the rule master, the salary structures ...) is answered from it. It is emptied by
   every statement that is not a SELECT, by every commit / rollback / savepoint, and whenever the connection is handed
   out or given back, so a request never sees its own change late and never sees anything from another request.

2. Version(engine): a number that changes whenever the database file is changed by anyone (SQLite counts this itself:
   PRAGMA data_version). An answer built at one version is the answer for as long as the version stands.

Nothing here knows a business rule. With an engine that was not prepared by install(), of() remembers nothing.
"""
from __future__ import annotations

import os
import sqlite3
import threading
import weakref

from sqlalchemy import event

_KEY = "hrintel_memo"
_READY: "weakref.WeakSet" = weakref.WeakSet()
ON = True                                     # False: nothing is remembered (the answers must be the same either way)
VERIFY = os.environ.get("HRINTEL_VERIFY") == "1"   # tests: every remembered answer is also worked out again and compared


def of(c) -> dict:
    """The memo of this connection ({} that is thrown away when the engine is not prepared)."""
    if not ON or c.engine not in _READY:
        return {}
    return c.info.setdefault(_KEY, {})


def get(c, key, make):
    m = of(c)
    if key not in m:
        m[key] = make()
    elif VERIFY:
        fresh = make()
        same = fresh[:2] == m[key][:2] if key == "rules" else fresh == m[key]     # the third part of "rules" is its own memo
        if not same:
            raise AssertionError(f"HRIntel memo '{key}' is out of date")
    return m[key]


def install(engine) -> None:
    if engine in _READY:
        return

    def drop(conn, *_a, **_k):
        conn.info.pop(_KEY, None)

    def statement(conn, _cursor, text, *_a, **_k):
        if text.lstrip()[:6].upper() != "SELECT":
            conn.info.pop(_KEY, None)

    def pool(_dbapi, record, *_a, **_k):
        record.info.pop(_KEY, None)

    event.listen(engine, "before_cursor_execute", statement)
    event.listen(engine, "after_cursor_execute", statement)
    for name in ("begin", "commit", "rollback", "savepoint", "rollback_savepoint", "release_savepoint"):
        event.listen(engine, name, drop)
    for name in ("checkout", "checkin"):
        event.listen(engine, name, pool)
    _READY.add(engine)


class Version:
    """Changes whenever the database changes. None when it cannot be told (not a SQLite file): then nothing is kept."""

    def __init__(self, engine):
        self._con, self._lock = None, threading.Lock()
        path = engine.url.database
        if ON and engine.url.get_backend_name() == "sqlite" and path and path != ":memory:":
            self._con = sqlite3.connect(path, check_same_thread=False, timeout=30)

    def now(self):
        if self._con is None:
            return None
        try:
            with self._lock:
                return self._con.execute("PRAGMA data_version").fetchone()[0]
        except sqlite3.Error:
            return None

    def close(self) -> None:
        if self._con is not None:
            with self._lock:
                self._con.close()
            self._con = None
