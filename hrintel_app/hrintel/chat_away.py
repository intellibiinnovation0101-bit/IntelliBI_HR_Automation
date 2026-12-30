"""30-Dec-2026 (IntelliBI Chat, out of office): who has leave today and has not punched in 30 minutes after their own shift started.

HRIntel works this out itself, from the same shifts, leave, holidays and punches it already uses for attendance, and keeps the answer in the
small table chat_away. IntelliBI Identity reads that table (read-only) and hands chat only the employee ID and the last day of the leave:
never the leave type or the reason. Rules:
  * the leave must be approved (a pending request counts only if the setting chat_away_pending is "1");
  * a half-day leave counts the same way: leave today and no punch-in by shift start + 30 minutes;
  * nothing is said before shift start + 30 minutes, on a weekly off, on a published holiday, or for someone not linked to the punch device;
  * nothing is said until the punches are known up to that time (punch loads are periodic), so nobody is shown away by mistake;
  * a punch-in at any time clears it at the next refresh.
"""
from __future__ import annotations

import logging

from sqlalchemy import delete, insert, select

from . import clock
from .attendance import Shifts, coverage, get_setting, holidays, put_setting
from .clock import weekday
from .schema import chat_away, employee, leave_app, raw_punch

log = logging.getLogger("hrintel")
GRACE_MIN = 30
LIVE = ("Active", "Probation", "Notice Period")
MARK = "chat_away_at"                       # setting: when the list was last rebuilt (Identity treats an old list as "unknown")


def compute(c, now=None) -> list:
    now = now or clock.now()
    d, mins = now.date().isoformat(), now.hour * 60 + now.minute
    states = ["Approved", "Cancellation Requested"] + (["Pending"] if get_setting(c, "chat_away_pending", "0") == "1" else [])
    until: dict = {}
    for l in c.execute(select(leave_app.c.emp_id, leave_app.c.d2).where(leave_app.c.status.in_(states), leave_app.c.d1 <= d, leave_app.c.d2 >= d)):
        if l[1] > until.get(l[0], ""):
            until[l[0]] = l[1]
    if not until or holidays(c).get(d):
        return []
    S, cover, out = Shifts(c), coverage(c), []
    for e in (dict(r) for r in c.execute(select(employee).where(employee.c.id.in_(list(until)))).mappings()):
        if e["status"] not in LIVE or not e["bio"] or (e["doj"] and e["doj"] > d) or (e["lwd"] and e["lwd"] < d):
            continue
        sh = S.of(e, d)
        if weekday(d) in sh.off:
            continue
        t = min(sh.start + GRACE_MIN, 1439)
        if mins < t or cover < f"{d} {t // 60:02d}:{t % 60:02d}:00":
            continue
        if c.execute(select(raw_punch.c.id).where(raw_punch.c.user_id == e["bio"], raw_punch.c.at >= d, raw_punch.c.at <= d + " 23:59:59").limit(1)).first():
            continue
        out.append(dict(emp_id=e["id"], d=d, until=until[e["id"]], at=clock.stamp()))
    return out


def refresh(engine, lock, now=None) -> int:
    with lock, engine.begin() as c:
        rows = compute(c, now)
        c.execute(delete(chat_away))
        if rows:
            c.execute(insert(chat_away), rows)
        put_setting(c, MARK, (now or clock.now()).strftime("%Y-%m-%d %H:%M:%S"))
    return len(rows)
