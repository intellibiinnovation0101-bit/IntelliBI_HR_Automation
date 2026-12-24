"""
Attendance calculations. Pure functions: punches + shift + rule values in, one day record out. No database, no clock.

The device does not record direction: the first punch of the day is the In-Time, the last is the Out-Time, and
punches within 5 minutes of each other count once.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Sequence

from .clock import add_days, weekday

SAME_PUNCH_MIN = 5


@dataclass(frozen=True)
class Shift:
    code: str = "GEN"
    name: str = "General"
    start: int = 600
    end: int = 1140
    brk: int = 0
    off: tuple = (6,)                    # Monday = 0 ... Sunday = 6


def collapse(punches: Sequence[int], gap: int = SAME_PUNCH_MIN) -> List[int]:
    out: List[int] = []
    for p in sorted(punches):
        if not out or p - out[-1] > gap:
            out.append(p)
    return out


def in_out(punches: Sequence[int], shift: Shift, complete: bool):
    p = collapse(punches)
    if not p:
        return None, None
    if len(p) > 1:
        return p[0], p[-1]
    # one punch: before the middle of the shift it is an arrival, after it a departure
    if not complete or p[0] < (shift.start + shift.end) / 2:
        return p[0], None
    return None, p[0]


def compute_day(d: str, punches: Sequence[int], shift: Shift, v: Dict[str, float], holiday: str = "",
                leave: Optional[dict] = None, reg: Optional[dict] = None, complete: bool = True) -> dict:
    """leave: {id, half}; reg: an APPROVED request {id, req_in, req_out}. complete=False: the day's punches may still
    be on their way (today, or a late load), so nobody is marked absent or missing a punch yet."""
    i, o = in_out(punches, shift, complete)
    full = int(v["hoursPerDay"] * 60)
    r = dict(in_m=i, out_m=o, orig_in=None, orig_out=None, orig_st="", work=0, eff=0, credit=0, short=0, late=0,
             early=0, reg_id="", leave_id=(leave or {}).get("id", ""), shift=shift.code,
             src="Biometric" if punches else "")
    if reg:
        before = compute_day(d, punches, shift, v, holiday, leave, None, complete)
        r.update(orig_in=i, orig_out=o, orig_st=before["st"], reg_id=reg["id"],
                 src="Biometric + Regularization" if punches else "Regularization")
        i = reg["req_in"] if reg.get("req_in") is not None else i
        o = reg["req_out"] if reg.get("req_out") is not None else o
        r.update(in_m=i, out_m=o)
    both = i is not None and o is not None
    if both:
        r["work"] = max(0, o - i)
        r["eff"] = max(0, r["work"] - shift.brk)
    half_leave = bool(leave and leave.get("half"))
    if weekday(d) in shift.off:
        r["st"] = "Weekly Off"
    elif holiday:
        r["st"], r["credit"] = "Holiday", full
    elif leave and not half_leave:
        r["st"], r["credit"] = "On Leave", full
    elif i is None and o is None:
        r["st"] = "Awaiting Data" if not complete else "Half Day" if half_leave else "Absent"
        r["credit"] = full // 2 if half_leave else 0
    else:
        need = full // 2 if half_leave else full
        if not half_leave:                           # on a half-day leave the arrival or departure time is not fixed
            r["late"] = i - shift.start if i is not None and i > shift.start + v["grace"] else 0
            r["early"] = shift.end - o if o is not None and o < shift.end else 0
        if not complete:                             # an early punch-out today may be a lunch break
            r["early"], r["st"], r["credit"] = 0, "Late" if r["late"] else "Present", r["eff"]
        elif both:
            r["short"] = max(0, need - r["eff"])
            r["credit"] = r["eff"] + (full // 2 if half_leave else 0)
            r["st"] = ("Half Day" if half_leave or r["eff"] < v["halfDayBelow"] else "Late" if r["late"]
                       else "Early Departure" if r["early"] else "Present")
        else:
            r["st"] = "Missing Punch-In" if i is None else "Missing Punch-Out"
            r["credit"] = full // 2 if half_leave else 0
    return r


def week_start(d: str) -> str:
    return add_days(d, -weekday(d))


def concede(r: dict, late_cfg, early_cfg, used: Dict[tuple, int], ws: str) -> dict:
    """Attendance concessions (24-Dec-2026). `r` is one computed day; `late_cfg` / `early_cfg` are (minutes, times per
    week) or None. `used` counts the concessions already used per (type, week) and is updated here, so the caller
    passes the days of a week in date order. A late arrival or early departure that is within the permitted minutes,
    while the weekly count is not used up, is covered: it is no longer late or early, the shortfall it caused is
    excused, and the real minutes are kept in late_c / early_c. Punches, work and effective hours never change.
    Anything outside the permitted minutes or the weekly count keeps the standard rules and uses no count."""
    r["late_c"] = r["early_c"] = 0
    if r["st"] in ("Weekly Off", "Holiday", "On Leave", "Absent", "Awaiting Data", "Half Day"):
        return r
    got = 0
    for kind, cfg, key in (("late", late_cfg, "late_c"), ("early", early_cfg, "early_c")):
        mins = r[kind]
        if not cfg or not mins or mins > cfg[0] or used.get((kind, ws), 0) >= cfg[1]:
            continue
        used[(kind, ws)] = used.get((kind, ws), 0) + 1
        r[key], r[kind] = mins, 0
        got += mins
    if got:
        r["short"] = max(0, r["short"] - got)
        if r["st"] in ("Late", "Early Departure"):
            r["st"] = "Late" if r["late"] else "Early Departure" if r["early"] else "Present"
    return r


ADJUSTABLE = ("Present", "Late", "Early Departure")


def adjust_week(items: Sequence[tuple]) -> dict:
    """Weekly hours adjustment (24-Dec-2026) for the days of ONE week of ONE employee, in date order.

    Each item is (record, daily requirement in minutes, limit, settled): `limit` is None where the adjustment is off for
    that day, else the most minutes the day may use (0 = no limit besides the balance). A normal working day with both
    punches earns the effective time above the requirement; a LATER day of the same week uses the balance against its
    remaining shortfall (after any concession). Nothing is carried to the next week and nothing earned later ever
    reverses an earlier day. Whether a day is a Half Day is decided before this step, on worked time and the configured
    half-day limit, and is left as it is: such a day neither earns nor uses. Punches, work and effective time never change.
    A fully covered day shows Present with no late, early or shortfall; the real minutes stay in late_a / early_a. A
    partly covered day keeps the standard rules for what is left. Returns the week's totals."""
    bal = earned = used = 0
    for r, full, limit, settled in items:
        r["earn"] = r["adj"] = r["late_a"] = r["early_a"] = 0
        if limit is None or not settled or r["st"] not in ADJUSTABLE or r["in_m"] is None or r["out_m"] is None:
            continue
        if r["eff"] > full:
            r["earn"] = r["eff"] - full
            bal += r["earn"]
            earned += r["earn"]
        elif r["short"] > 0 and bal > 0:
            u = min(bal, r["short"], limit or bal)
            r["adj"], r["short"] = u, r["short"] - u
            bal -= u
            used += u
            if r["short"] == 0:
                r["late_a"], r["early_a"] = r["late"], r["early"]
                r["late"] = r["early"] = 0
                r["st"] = "Present"
    return dict(earned=earned, used=used, balance=bal)


def assess(days: Sequence[dict], ym: str, v_for: Callable[[str], Dict[str, float]],
           hourly_rate: Optional[float] = None) -> dict:
    """Working-hour shortfalls of one employee in one month, treated as the approved proposal says.

    `days` may start before the month: the weekly tolerance of a week that began in the previous month is already
    used up by a shortfall there. A day already counted as a Half Day is not deducted by the hour as well.
    Without `hourly_rate` (no salary on record, or a reader who may not see pay) the hours are given, not the amount.
    """
    week: Dict[str, int] = {}
    out = dict(rows=[], fine=0, hrs=0, hrAmt=0 if hourly_rate else None, count=0, waived=0)
    for r in sorted(days, key=lambda x: x["d"]):
        if not r["short"] or r["in_m"] is None or r["out_m"] is None or r["st"] == "Half Day":
            continue
        v, mine, n = v_for(r["d"]), r["d"].startswith(ym), r["short"]
        row = dict(d=r["d"], short=n, amt=0, hrs=0)
        if n <= v["tolMin"]:
            k = week_start(r["d"])
            week[k] = week.get(k, 0) + 1
            if week[k] <= v["tolPerWeek"]:
                row.update(kind="Waived", why=f"Shortfall of {n} min is within the {v['tolMin']:g}-minute tolerance "
                                              f"and is instance {week[k]} this week.")
            else:
                row.update(kind="Fine", amt=v["fine"], why=f"Instance {week[k]} of a tolerance shortfall in the same "
                                                           "week. Shortfall fine applies.")
        else:
            h = math.ceil(n / 60)
            row.update(kind="Hourly", hrs=h, amt=round(h * hourly_rate, 2) if hourly_rate else None,
                       why=f"Shortfall of {n} min exceeds the tolerance. Rounded up to {h} hour{'s' if h > 1 else ''} "
                           "at the hourly rate.")
        if not mine:
            continue
        out["count"] += 1
        out["rows"].append(row)
        out["waived"] += row["kind"] == "Waived"
        out["hrs"] += row["hrs"]
        if row["kind"] == "Fine":
            out["fine"] += row["amt"]
        elif row["kind"] == "Hourly" and hourly_rate:
            out["hrAmt"] += row["amt"]
    out["escalate"] = out["count"] > v_for(ym + "-01")["esc"]
    return out
