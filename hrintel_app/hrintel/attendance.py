"""Keeps attendance_day in step with the punches, approved leave, holidays, shifts, regularizations and rules."""
from __future__ import annotations

from sqlalchemy import delete, func, insert, select

from . import clock
from .engine import Shift, compute_day
from .rules import RANK, Rules, applies
from .schema import (attendance_day, employee, holiday, holiday_cal, leave_app, raw_punch, regularization, setting,
                     shift, shift_alloc, sync_run)

SETTLE_MIN = 120                 # a day is complete once data was read this long after the shift ended


def get_setting(c, k: str, default: str = "") -> str:
    return c.execute(select(setting.c.v).where(setting.c.k == k)).scalar() or default


def put_setting(c, k: str, v: str) -> None:
    c.execute(delete(setting).where(setting.c.k == k))
    c.execute(insert(setting).values(k=k, v=v))


def coverage(c) -> str:
    """Up to when punches are known to have been read."""
    return c.execute(select(func.max(sync_run.c.coverage)).where(sync_run.c.status == "Completed")).scalar() or ""


def holidays(c) -> dict:
    """Only a published calendar affects attendance and leave."""
    q = select(holiday.c.d, holiday.c.name).join(holiday_cal, holiday_cal.c.year == holiday.c.year).where(
        holiday_cal.c.stage == 3, holiday.c.d != "", holiday.c.mand == "Mandatory")
    return {d: n for d, n in c.execute(q)}


def settled(cover: str, d: str, sh: Shift) -> bool:
    t = min(sh.end + SETTLE_MIN, 1439)
    return cover >= f"{d} {t // 60:02d}:{t % 60:02d}:00"


class Shifts:
    def __init__(self, c):
        self.shifts = [dict(r) for r in c.execute(select(shift).where(shift.c.status.in_(("Active", "Superseded")))).mappings()]
        self.alloc = [dict(r) for r in c.execute(select(shift_alloc)).mappings()]

    def of(self, emp: dict, d: str) -> Shift:
        hits = [a for a in self.alloc if a["eff"] <= d and applies(a["level"], a["target"], emp)]
        code = max(hits, key=lambda a: (RANK[a["level"]], a["eff"], a["id"]))["code"] if hits else "GEN"
        vs = [s for s in self.shifts if s["code"] == code] or self.shifts
        live = [s for s in vs if s["eff"] <= d and (not s["till"] or s["till"] >= d)]
        s = max(live, key=lambda x: (x["eff"], x["id"])) if live else min(vs, key=lambda x: (x["eff"], x["id"]))
        return Shift(s["code"], s["name"], s["start_m"], s["end_m"], s["brk"], tuple(int(x) for x in s["off_days"].split(",") if x))


def process(c, emp_ids=None, start: str = "", end: str = "") -> int:
    """Rebuild day records. Returns how many were written."""
    first = c.execute(select(func.min(raw_punch.c.at))).scalar()
    if not first:
        return 0                                   # no attendance source yet: nobody is marked absent
    begin, today = get_setting(c, "attendance_from", first[:10]), clock.today()
    start, end = max(start or begin, begin), min(end or today, today)
    emps = [dict(r) for r in c.execute(select(employee)).mappings() if emp_ids is None or r["id"] in emp_ids]
    if start > end or not emps:
        return 0
    R, S, H, cover = Rules(c), Shifts(c), holidays(c), coverage(c)
    punches: dict = {}
    for u, at in c.execute(select(raw_punch.c.user_id, raw_punch.c.at).where(raw_punch.c.at >= start, raw_punch.c.at <= end + " 23:59:59")):
        punches.setdefault((u, at[:10]), []).append(int(at[11:13]) * 60 + int(at[14:16]))
    leaves: dict = {}
    for l in c.execute(select(leave_app).where(leave_app.c.status.in_(("Approved", "Cancellation Requested")),
                                               leave_app.c.d2 >= start, leave_app.c.d1 <= end)).mappings():
        for d in clock.days(max(l["d1"], start), min(l["d2"], end)):
            leaves[(l["emp_id"], d)] = dict(l)
    regs = {(r["emp_id"], r["d"]): dict(r) for r in c.execute(select(regularization).where(
        regularization.c.status == "Approved", regularization.c.d >= start, regularization.c.d <= end)
        .order_by(regularization.c.decided_at)).mappings()}
    rows = []
    for e in emps:
        c.execute(delete(attendance_day).where(attendance_day.c.emp_id == e["id"], attendance_day.c.d >= start, attendance_day.c.d <= end))
        if not e["bio"]:
            continue                               # not mapped to the device: listed for HR, never marked absent
        for d in clock.days(max(start, e["doj"] or start), min(end, e["lwd"] or end)):
            sh, k = S.of(e, d), (e["id"], d)
            p = punches.get((e["bio"], d), [])
            r = compute_day(d, p, sh, R.values(d, e), H.get(d, ""), leaves.get(k), regs.get(k), settled(cover, d, sh))
            rows.append(dict(r, emp_id=e["id"], d=d, raw=",".join(map(str, sorted(p)))))
    if rows:
        c.execute(insert(attendance_day), rows)
    return len(rows)


def unmapped(c) -> list:
    """Device users nobody is linked to. They are listed, never guessed."""
    q = select(raw_punch.c.user_id, func.count(), func.min(raw_punch.c.at), func.max(raw_punch.c.at)).where(
        ~raw_punch.c.user_id.in_(select(employee.c.bio).where(employee.c.bio.is_not(None)))).group_by(raw_punch.c.user_id)
    return [dict(bio=u, n=n, first=a, last=b) for u, n, a, b in c.execute(q)]
