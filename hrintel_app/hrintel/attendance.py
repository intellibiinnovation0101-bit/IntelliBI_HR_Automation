"""Keeps attendance_day in step with the punches, approved leave, holidays, shifts, regularizations and rules."""
from __future__ import annotations

from dataclasses import replace

from sqlalchemy import delete, func, insert, select

from . import clock, memo
from .engine import Shift, adjust_week, compute_day, concede, week_start
from .rules import RANK, Rules, applies
from .schema import (attendance_day, emp_place, employee, holiday, holiday_cal, leave_app, raw_punch, regularization,
                     roster_day, roster_week, setting, shift, shift_alloc, sync_run)
from .clock import weekday

OFF = "OFF"                      # a roster day that is the weekly off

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


def _days(s: str) -> tuple:
    return tuple(int(x) for x in s.split(",") if x != "")


class Shifts:
    """The schedule of one employee on one date, in this order: the approved weekly roster (only for someone on a
    flexible schedule that day), the employee's shift allocation with its weekly off, the weekly off of the shift."""

    def __init__(self, c):
        # 29-Dec-2026 (speed): the shift tables are read once per request and shared by every Shifts(c) of that request
        self.shifts, self.alloc, self.place, self.roster = memo.get(c, "shifts", lambda: self._load(c))
        self.conc = any(a.get(k) for a in self.alloc for k in ("late_min", "early_min"))
        self.adjust = any(a.get("wadj") is not None for a in self.alloc)
        self._found: dict = {}

    @staticmethod
    def _load(c) -> tuple:
        shifts = [dict(r) for r in c.execute(select(shift).where(shift.c.status.in_(("Active", "Superseded", "Retired")))).mappings()]
        alloc = [dict(r) for r in c.execute(select(shift_alloc)).mappings()]
        place: dict = {}
        for r in c.execute(select(emp_place).order_by(emp_place.c.eff, emp_place.c.id)).mappings():
            place.setdefault(r["emp_id"], []).append(dict(r))
        roster: dict = {}
        for e, d, code in c.execute(select(roster_day.c.emp_id, roster_day.c.d, roster_day.c.code).join(roster_week, roster_week.c.id == roster_day.c.rw)
                                    .where(roster_week.c.status.in_(("Active", "Superseded"))).order_by(roster_week.c.decided_at, roster_week.c.id)):
            roster[(e, d)] = code
        return shifts, alloc, place, roster

    def at(self, emp: dict, d: str) -> dict:
        """The employee as placed on that date: department, designation and branch of that day."""
        rows = self.place.get(emp.get("id"))
        if not rows:
            return emp
        r = ([p for p in rows if p["eff"] <= d] or rows[:1])[-1]
        return dict(emp, dept=r["dept"], desig=r["desig"], branch=r["branch"])

    def allocation(self, emp: dict, d: str):
        # 29-Dec-2026 (speed): asked several times for the same person and date while one screen is built
        k = (emp.get("id"), emp.get("branch"), emp.get("dept"), emp.get("desig"), d)
        if k not in self._found:
            e = self.at(emp, d)
            hits = [a for a in self.alloc if a["eff"] <= d and (not a["till"] or a["till"] >= d) and applies(a["level"], a["target"], e)]
            self._found[k] = max(hits, key=lambda a: (RANK[a["level"]], a["eff"], a["id"])) if hits else None
        return self._found[k]

    def shift(self, code: str, d: str) -> Shift:
        vs = [s for s in self.shifts if s["code"] == code] or [s for s in self.shifts if s["code"] == "GEN"] or self.shifts
        live = [s for s in vs if s["eff"] <= d and (not s["till"] or s["till"] >= d)]
        s = max(live, key=lambda x: (x["eff"], x["id"])) if live else min(vs, key=lambda x: (x["eff"], x["id"]))
        return Shift(s["code"], s["name"], s["start_m"], s["end_m"], s["brk"], _days(s["off_days"]))

    def usual(self, emp: dict, d: str) -> Shift:
        """The schedule without a roster: the allocated shift, with the weekly off of the allocation if it sets one."""
        a = self.allocation(emp, d)
        sh = self.shift(a["code"] if a else "GEN", d)
        return replace(sh, off=_days(a["off_days"])) if a and a["off_mode"] in ("Fixed", "Flexible") and a["off_days"] != "" else sh

    def concession(self, emp: dict, d: str, kind: str):
        """(permitted minutes, times per week) of `kind` ('late' or 'early') from the most specific allocation in force
        that sets it, else None. Each type is looked up on its own."""
        e = self.at(emp, d)
        hits = [a for a in self.alloc if a["eff"] <= d and (not a["till"] or a["till"] >= d) and applies(a["level"], a["target"], e)
                and a.get(kind + "_min") and a.get(kind + "_n")]
        a = max(hits, key=lambda a: (RANK[a["level"]], a["eff"], a["id"])) if hits else None
        return (a[kind + "_min"], a[kind + "_n"]) if a else None

    def adjustment(self, emp: dict, d: str):
        """None when the weekly hours adjustment is off for that employee and date, else the most minutes one day may use
        (0 = no limit). The most specific allocation in force that sets it wins, so an allocation that only sets a shift or a
        concession does not override it, and an Off at a narrower level beats an On at a wider one. Nothing set = off."""
        e = self.at(emp, d)
        hits = [a for a in self.alloc if a["eff"] <= d and (not a["till"] or a["till"] >= d) and applies(a["level"], a["target"], e)
                and a.get("wadj") is not None]
        a = max(hits, key=lambda a: (RANK[a["level"]], a["eff"], a["id"])) if hits else None
        return (a.get("wadj_max") or 0) if a and a["wadj"] else None

    def flexible(self, emp: dict, d: str):
        """(flexible timing, flexible weekly off) for someone whose schedule comes from the roster that day, else None."""
        a = self.allocation(emp, d)
        if a and (a["timing"] == "Flexible" or a["off_mode"] == "Flexible"):
            return a["timing"] == "Flexible", a["off_mode"] == "Flexible"
        return None

    def of(self, emp: dict, d: str) -> Shift:
        sh, f = self.usual(emp, d), self.flexible(emp, d)
        r = self.roster.get((emp.get("id"), d)) if f else None
        if not r:
            return sh
        if r == OFF:
            return replace(sh, off=(weekday(d),)) if f[1] else sh
        base = self.shift(r, d) if f[0] else sh
        return replace(base, off=() if f[1] else sh.off)


def weekly(S: Shifts, e: dict, recs: list) -> list:
    """The two week-based steps over one employee's computed days, in date order: the Late / Early concessions, then the
    weekly hours adjustment on what they leave. `recs` = [(date, record, daily requirement in minutes, settled)]; returns the
    finished records in the same order. Shared by the live calculation and the rule simulator."""
    used: dict = {}
    out, weeks = [], {}
    for d, r, full, ok in recs:
        r = concede(r, S.concession(e, d, "late"), S.concession(e, d, "early"), used, week_start(d)) if S.conc else dict(r, late_c=0, early_c=0)
        out.append(r)
        weeks.setdefault(week_start(d), []).append((r, full, S.adjustment(e, d) if S.adjust else None, ok))
    for items in weeks.values():
        adjust_week(items)
    return out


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
    if S.conc or S.adjust:                         # a week is counted from its Monday, so it is rebuilt from there
        start, end = max(week_start(start), begin), min(clock.add_days(week_start(end), 6), today)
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
        recs, raws = [], []
        for d in clock.days(max(start, e["doj"] or start), min(end, e["lwd"] or end)):
            sh, k = S.of(e, d), (e["id"], d)
            p = punches.get((e["bio"], d), [])
            v, ok = R.values(d, S.at(e, d)), settled(cover, d, sh)
            recs.append((d, compute_day(d, p, sh, v, H.get(d, ""), leaves.get(k), regs.get(k), ok), int(v["hoursPerDay"] * 60), ok))
            raws.append(",".join(map(str, sorted(p))))
        for (d, _, _, _), r, raw in zip(recs, weekly(S, e, recs), raws):
            rows.append(dict(r, emp_id=e["id"], d=d, raw=raw))
    if rows:
        c.execute(insert(attendance_day), rows)
    from . import compoff                          # work on a holiday earns Compensatory Off: claims follow the records
    compoff.scan(c, emp_ids, start, end)
    return len(rows)


def unmapped(c) -> list:
    """Device users nobody is linked to. They are listed, never guessed."""
    q = select(raw_punch.c.user_id, func.count(), func.min(raw_punch.c.at), func.max(raw_punch.c.at)).where(
        ~raw_punch.c.user_id.in_(select(employee.c.bio).where(employee.c.bio.is_not(None)))).group_by(raw_punch.c.user_id)
    return [dict(bio=u, n=n, first=a, last=b) for u, n, a, b in c.execute(q)]
