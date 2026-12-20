"""The one place that reads the date and time, so tests can fix it."""
from __future__ import annotations

import datetime as dt

_fixed = None


def set_now(value) -> None:
    global _fixed
    _fixed = value


def now() -> dt.datetime:
    return _fixed or dt.datetime.now()


def stamp() -> str:
    return now().strftime("%Y-%m-%d %H:%M:%S")


def today() -> str:
    return now().date().isoformat()


def add_days(iso: str, n: int) -> str:
    return (dt.date.fromisoformat(iso) + dt.timedelta(days=n)).isoformat()


def add_months(iso: str, n: int) -> str:
    d = dt.date.fromisoformat(iso)
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    last = (dt.date(y + (m == 11), (m + 1) % 12 + 1, 1) - dt.timedelta(days=1)).day
    return dt.date(y, m + 1, min(d.day, last)).isoformat()


def days(a: str, b: str):
    while a <= b:
        yield a
        a = add_days(a, 1)


def weekday(iso: str) -> int:
    """Monday = 0 ... Sunday = 6."""
    return dt.date.fromisoformat(iso).weekday()


def month_end(ym: str) -> str:
    return add_days(add_months(ym + "-01", 1), -1)
