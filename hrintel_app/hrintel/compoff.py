"""Compensatory Off for work on a designated holiday (24-Dec-2026).

An employee with an In and an Out punch on a published mandatory holiday, with at least the minimum time worked
(rule compOffMin), earns the days of rule compOffDays. The claim is made from the attendance records by `scan`, is
approved by the Reporting Manager (unless rule compOffApproval is switched off) and then credited to the Comp Off
balance, which is kept apart from the Earned Leave ledger. One claim per employee and holiday date, so a rebuild of
the attendance never credits twice. Used through leave type CO."""
from __future__ import annotations

from sqlalchemy import insert, select, update

from . import clock
from .rules import Rules
from .schema import app_user, attendance_day, comp_off, employee, leave_app

KEYS = ("compOffDays", "compOffMin", "compOffApproval", "compOffExpiry")


def _approver(c, e: dict) -> str:
    """The reporting manager; with none, the first HR Head, then the Director. Never the employee."""
    m = e.get("mgr")
    if m and m != e["id"] and c.execute(select(employee.c.status).where(employee.c.id == m)).scalar() not in (None, "Relieved"):
        return m
    users = [(i, r.split(",")) for i, r in c.execute(select(app_user.c.emp_id, app_user.c.roles).where(app_user.c.active.is_(True)))]
    return next((i for role in ("HR Head", "Director") for i, roles in users if role in roles and i != e["id"]), "")


def _next(c) -> str:
    nums = [int(i.split("-")[1]) for i, in c.execute(select(comp_off.c.id)) if i.split("-")[1].isdigit()]
    return f"CO-{max(nums, default=0) + 1:04d}"


def scan(c, emp_ids=None, start: str = "", end: str = "") -> int:
    """Creates, withdraws or flags claims for the holidays in [start, end] (a holiday counts once it is over).
    Returns how many claims were created."""
    from .attendance import holidays
    today = clock.today()
    H = {d: n for d, n in holidays(c).items() if (not start or d >= start) and (not end or d <= end) and d < today}
    R = Rules(c)
    if not H or R.approved("compOffDays", today) is None:
        return 0
    emps = {r["id"]: dict(r) for r in c.execute(select(employee)).mappings()}
    q = select(attendance_day).where(attendance_day.c.d.in_(list(H)), attendance_day.c.st == "Holiday")
    if emp_ids is not None:
        q = q.where(attendance_day.c.emp_id.in_(list(emp_ids)))
    have = {(r["emp_id"], r["d"]): dict(r) for r in c.execute(select(comp_off).where(comp_off.c.d.in_(list(H)))).mappings()}
    seen, made = set(), 0
    for r in c.execute(q).mappings():
        e = emps.get(r["emp_id"])
        if not e:
            continue
        k = (r["emp_id"], r["d"])
        v = R.values(r["d"], e)
        ok = r["in_m"] is not None and r["out_m"] is not None and (r["eff"] or 0) >= v["compOffMin"]
        row = have.get(k)
        if ok:
            seen.add(k)
        if ok and row is None:
            auto = not v["compOffApproval"]
            c.execute(insert(comp_off).values(id=_next(c), emp_id=e["id"], d=r["d"], hname=H[r["d"]], days=v["compOffDays"], status="Credited" if auto else "Pending",
                                              on=today, approver="" if auto else _approver(c, e), decided_by="", decided_at=clock.stamp() if auto else "",
                                              decision_note="Credited automatically" if auto else "", in_m=r["in_m"], out_m=r["out_m"], work=r["eff"], flag=""))
            made += 1
        elif ok and row["status"] == "Withdrawn":
            c.execute(update(comp_off).where(comp_off.c.id == row["id"]).values(status="Pending", approver=_approver(c, e), in_m=r["in_m"], out_m=r["out_m"], work=r["eff"], flag=""))
        elif ok and row["flag"]:
            c.execute(update(comp_off).where(comp_off.c.id == row["id"]).values(flag="", in_m=r["in_m"], out_m=r["out_m"], work=r["eff"]))
    for k, row in have.items():
        if k in seen or emp_ids is not None and k[0] not in emp_ids:
            continue
        if row["status"] == "Pending":
            c.execute(update(comp_off).where(comp_off.c.id == row["id"]).values(status="Withdrawn", flag="Punches no longer support the claim"))
        elif row["status"] == "Credited" and not row["flag"]:
            c.execute(update(comp_off).where(comp_off.c.id == row["id"]).values(flag="Punches changed after the credit. HR to review"))
    return made


def balances(c, ids) -> dict:
    """Earned, used (approved CO leave), waiting (pending CO leave), expired and available days per employee.
    Credits are used oldest first; with an expiry rule a credit that is not used within it lapses."""
    today, R = clock.today(), Rules(c)
    out = {i: dict(earned=0.0, used=0.0, pending=0.0, expired=0.0, avail=0.0) for i in ids}
    lots: dict = {}
    for r in c.execute(select(comp_off).where(comp_off.c.status == "Credited").order_by(comp_off.c.decided_at, comp_off.c.id)).mappings():
        if r["emp_id"] in out:
            lots.setdefault(r["emp_id"], []).append(dict(r))
    use: dict = {}
    for a in c.execute(select(leave_app).where(leave_app.c.type == "CO", leave_app.c.status.in_(("Pending", "Approved", "Cancellation Requested")))).mappings():
        b = out.get(a["emp_id"])
        if b is None:
            continue
        if a["status"] == "Pending":
            b["pending"] += a["days"]
        else:
            b["used"] += a["days"]
            use[a["emp_id"]] = use.get(a["emp_id"], 0) + a["days"]
    for e, rows in lots.items():
        b, left = out[e], use.get(e, 0)
        try:
            life = R.approved("compOffExpiry", today, {"id": e}) or 0
        except KeyError:
            life = 0
        for r in rows:
            b["earned"] += r["days"]
            take = min(left, r["days"])
            left -= take
            rest = r["days"] - take
            if life and clock.add_days((r["decided_at"] or r["on"])[:10], int(life)) < today:
                b["expired"] += rest
            else:
                b["avail"] += rest
    return out
