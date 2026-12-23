"""
Weekly roster for employees on a flexible schedule (set in Allocate Shift: flexible timing, flexible weekly off, or both).

A roster is one version of the plan of some employees for one Monday-to-Sunday week. The reporting manager of the
person who prepared it approves it (Configuration > Approval Workflows can add levels); a roster the Director prepares
is in force at once. The newest approved version of a day wins, older versions stay as the schedule history. A week
without an approved roster keeps the usual shift and weekly off of the allocation. Past days change only with a reason,
and never in a month whose payroll is locked.
"""
from __future__ import annotations

from sqlalchemy import insert, select, update

from . import clock, flow
from .access import Ctx, Forbidden, Refuse
from .attendance import OFF, Shifts, holidays, process
from .clock import add_days, weekday
from .engine import week_start
from .schema import leave_app, payroll_run, roster_day, roster_week, shift
from .service import audit, history, leave_days, ledger_add, one, txt

PLAN_WEEKS = (-1, 5)            # the snapshot carries the schedule from last week to four weeks ahead
MAX_RUN = 10                    # working days in a row before the roster warns


def _days(ws: str) -> list:
    return [add_days(ws, i) for i in range(7)]


def _nice(d: str) -> str:
    return f"{int(d[8:])} {['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][int(d[5:7]) - 1]} {d[:4]}"


def code_of(S: Shifts, e: dict, d: str) -> str:
    sh = S.of(e, d)
    return OFF if weekday(d) in sh.off else sh.code


def may_plan(x: Ctx, e: dict) -> bool:
    if "Director" in x.roles or x.can["ruleHR"]:
        return True
    return e["id"] != x.id and e["id"] in x.scope and "Reporting Manager" in x.roles


def _locked(c, d: str) -> bool:
    return bool(c.execute(select(payroll_run.c.locked_at).where(payroll_run.c.ym == d[:7])).scalar())


def save(x: Ctx, d: dict):
    """Sends a week's plan for approval, or puts it in force when the Director prepared it."""
    ws = str(d.get("ws") or "")
    try:
        if weekday(ws) != 0:
            raise ValueError
    except ValueError:
        raise Refuse("Select a week that starts on a Monday.", "ws")
    plan, today, days = d.get("days") or {}, clock.today(), _days(ws)
    if not isinstance(plan, dict) or not plan:
        raise Refuse("Plan at least one employee.")
    S, H = Shifts(x.c), holidays(x.c)
    live = {s for s, in x.c.execute(select(shift.c.code).where(shift.c.status == "Active"))}
    rows, warn, changed, past = [], [], set(), False
    for eid, codes in plan.items():
        e = x.people.get(str(eid))
        if not e or e["status"] == "Relieved":
            raise Refuse("Select employees who are working.")
        if not may_plan(x, e):
            raise Forbidden(f"You cannot plan the roster of {e['name']}.")
        if not isinstance(codes, list) or len(codes) != 7:
            raise Refuse(f"Plan all seven days for {e['name']}.")
        offs, flex_off, mine = 0, 0, []
        for d1, code in zip(days, codes):
            if d1 < (e["doj"] or d1) or e["lwd"] and d1 > e["lwd"]:
                continue
            f = S.flexible(e, d1)
            if not f:
                continue
            u, code = S.usual(e, d1), str(code or "")
            if code != OFF and code not in live:
                raise Refuse(f"Select a shift for {e['name']} on {_nice(d1)}.")
            if not f[1]:                               # the weekly off is fixed: the day follows the usual weekly off
                code = OFF if weekday(d1) in u.off else code
            if code != OFF and not f[0]:               # the timing is fixed: the usual shift
                code = u.code
            flex_off += f[1]
            offs += f[1] and code == OFF
            if code != code_of(S, e, d1):
                changed.add(eid)
                if d1 < today:
                    past = True
                    if _locked(x.c, d1):
                        raise Refuse(f"The payroll of {d1[:7]} is locked, so {_nice(d1)} cannot change any more.")
            if code == OFF and d1 in H:
                warn.append(f"{e['name']}: the weekly off on {_nice(d1)} falls on {H[d1]}. Choose another day, or no extra day is given.")
            mine.append((d1, code))
            rows.append(dict(emp_id=eid, d=d1, code=code))
        if flex_off == 7 and offs != 1 or flex_off < 7 and offs > 1:
            raise Refuse(f"Plan exactly one weekly off for {e['name']} in this week." if flex_off == 7 else f"Plan at most one weekly off for {e['name']} in this week.")
        before = [code_of(S, e, d1) for d1 in _days(add_days(ws, -7))]
        run = best = 0
        for code in before + [c for _, c in mine]:
            run = 0 if code == OFF else run + 1
            best = max(best, run)
        if best > MAX_RUN:
            warn.append(f"{e['name']} works {best} days in a row across two weeks.")
    if not rows:
        raise Refuse("Nobody in this plan is on a flexible schedule in this week. HR sets that in Allocate Shift.")
    if not changed:
        raise Refuse("Nothing was changed.")
    reason = txt(d, "reason", "the reason for changing past days", 5 if past else 0, 500)
    busy = x.c.execute(select(roster_day.c.emp_id).join(roster_week, roster_week.c.id == roster_day.c.rw).where(
        roster_week.c.ws == ws, roster_week.c.status == "Pending Approval", roster_day.c.emp_id.in_(changed))).first()
    if busy:
        raise Refuse(f"A roster of {x.name(busy[0])} for this week already waits for approval. Withdraw it first, or wait for the decision.")
    rows = [r for r in rows if r["emp_id"] in changed]
    director = "Director" in x.roles
    rid = x.c.execute(insert(roster_week).values(ws=ws, status="Active" if director else "Pending Approval", by_id=x.id, at=clock.stamp(), reason=reason,
                                                 appr_id=x.id if director else "", decided_at=clock.stamp() if director else "")).inserted_primary_key[0]
    x.c.execute(insert(roster_day), [dict(r, rw=rid) for r in rows])
    who = ", ".join(x.name(e) for e in sorted(changed))
    title = f"Weekly Roster {_nice(ws)} to {_nice(add_days(ws, 6))} · {who}"
    if director:
        audit(x, "Approved roster (own proposal)", f"Roster {rid} · week of {ws}", "", who)
        apply(x, rid)
        msg = "Roster saved. It is in force now."
    else:
        s = flow.start(x, "roster", str(rid), title, emp=x.id)
        audit(x, "Proposed roster", f"Roster {rid} · week of {ws}", "", who)
        msg = f"Roster sent to {x.name(s['approver'])} for approval. Until then the current plan stays in force."
    return msg + (" Please check: " + " ".join(warn) if warn else "")


def apply(x: Ctx, rid: int) -> None:
    """An approved roster: attendance and leave of its days follow it, and the employees are told."""
    c, rw = x.c, one(x.c, roster_week, rid)
    mine = [dict(r) for r in c.execute(select(roster_day).where(roster_day.c.rw == rid)).mappings()]
    pairs, emps = {(r["emp_id"], r["d"]) for r in mine}, sorted({r["emp_id"] for r in mine})
    for o in c.execute(select(roster_week.c.id).where(roster_week.c.ws == rw["ws"], roster_week.c.status == "Active", roster_week.c.id != rid)).all():
        theirs = {(e, d) for e, d in c.execute(select(roster_day.c.emp_id, roster_day.c.d).where(roster_day.c.rw == o[0]))}
        if theirs <= pairs:
            c.execute(update(roster_week).where(roster_week.c.id == o[0]).values(status="Superseded"))
    end = add_days(rw["ws"], 6)
    process(c, emps, rw["ws"], end)
    for l in c.execute(select(leave_app).where(leave_app.c.emp_id.in_(emps), leave_app.c.status.in_(("Approved", "Pending", "Cancellation Requested")),
                                               leave_app.c.d1 <= end, leave_app.c.d2 >= rw["ws"])).mappings():
        e = x.people[l["emp_id"]]
        n = leave_days(c, e, l["d1"], l["d2"], bool(l["half"]))
        if n != l["days"]:
            c.execute(update(leave_app).where(leave_app.c.id == l["id"]).values(days=n))
            if l["type"] == "EL" and l["status"] != "Pending":
                ledger_add(c, e["id"], l["d1"], "Debit", l["days"] - n, f"Roster change · {l['id']}", f"LVR:{l['id']}:{rid}")
            if l["type"] == "CO" and l["status"] != "Pending":
                from . import compoff
                compoff.release(c, l["id"])
                compoff.use(c, e["id"], l["d1"], l["d2"], n, l["id"])
            history(x, e["id"], clock.today(), "Leave Recounted", f"{l['id']}: {l['days']:g} to {n:g} day(s) after the roster of the week of {rw['ws']}")
    from .notify import _queue                       # notify imports this module's neighbours; import here to stay acyclic
    mode = x.cfg.get("email_mode", "log")
    for eid in emps:
        e = x.people[eid]
        plan = {r["d"]: r["code"] for r in mine if r["emp_id"] == eid}
        S = Shifts(c)
        lines = [f"{_nice(d1)} ({['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'][weekday(d1)]}): "
                 + ("Weekly Off" if code_of(S, e, d1) == OFF else (lambda s: f"{s.name}, {s.start // 60:02d}:{s.start % 60:02d} to {s.end // 60:02d}:{s.end % 60:02d}")(S.of(e, d1)))
                 for d1 in _days(rw["ws"]) if d1 in plan]
        _queue(c, mode, f"roster:{rid}:{eid}", "Roster Approved", e, dict(mgr=x.people.get(e["mgr"], {}).get("email", ""), hr=[]),
               f"Your schedule for the week of {_nice(rw['ws'])}", ["Your schedule was approved:"] + lines + ["You can see it in HRIntel > My Attendance."], False)


def _hook(x: Ctx, rec: str, event: str, step: dict, d: dict):
    rw = one(x.c, roster_week, int(rec))
    if event == "approved":
        x.c.execute(update(roster_week).where(roster_week.c.id == rw["id"]).values(status="Active", appr_id=x.id, decided_at=clock.stamp()))
        apply(x, rw["id"])
        return "Roster approved. It is in force now."
    if event == "rejected":
        x.c.execute(update(roster_week).where(roster_week.c.id == rw["id"]).values(status="Rejected", appr_id=x.id, decided_at=clock.stamp()))
        return "Roster rejected. The current plan stays in force."
    return None


def withdraw(x: Ctx, d: dict):
    rw = one(x.c, roster_week, d.get("id"))
    if rw["status"] != "Pending Approval":
        raise Refuse("This roster is already decided.")
    if rw["by_id"] != x.id:
        raise Forbidden("Only the person who prepared this roster can withdraw it.")
    x.c.execute(update(roster_week).where(roster_week.c.id == rw["id"]).values(status="Withdrawn"))
    flow.close(x.c, "roster", str(rw["id"]))
    audit(x, "Withdrew roster", f"Roster {rw['id']} · week of {rw['ws']}", "Pending Approval", "Withdrawn")
    return "Roster withdrawn. The current plan stays in force."


def missing(c, S: Shifts, people: dict, ws: str, approved: bool = False) -> dict:
    """Manager -> employees on a flexible schedule in that week with no approved (or, unless `approved`, pending) roster for it."""
    days, out = _days(ws), {}
    have = {e for e, in c.execute(select(roster_day.c.emp_id).join(roster_week, roster_week.c.id == roster_day.c.rw).where(
        roster_week.c.ws == ws, roster_week.c.status.in_(("Active", "Superseded") if approved else ("Active", "Superseded", "Pending Approval"))))}
    for e in people.values():
        if e["status"] != "Relieved" and e["id"] not in have and any(S.flexible(e, d1) for d1 in days if d1 >= (e["doj"] or d1)):
            out.setdefault(e["mgr"], []).append(e["id"])
    return out


def snap(x: Ctx, steps) -> dict:
    c, today = x.c, clock.today()
    S, start = Shifts(c), add_days(week_start(today), 7 * PLAN_WEEKS[0])
    days = [add_days(start, i) for i in range(7 * (PLAN_WEEKS[1] - PLAN_WEEKS[0]))]
    plan, flex = {}, {}
    for i in sorted(x.scope):
        e = x.people.get(i)
        if not e or e["status"] == "Relieved":
            continue
        plan[i] = [code_of(S, e, d1) if d1 >= (e["doj"] or d1) else "" for d1 in days]
        hit = next((d1 for d1 in days if d1 >= today and S.flexible(e, d1)), None) or next((d1 for d1 in days if S.flexible(e, d1)), None)
        if hit:
            f, u = S.flexible(e, hit), S.usual(e, hit)
            flex[i] = dict(t=f[0], o=f[1], code=u.code, off=",".join(map(str, u.off)), planner=may_plan(x, e))
    weeks = []
    oldest = add_days(start, -7 * 12)
    for w in c.execute(select(roster_week).where(roster_week.c.ws >= oldest).order_by(roster_week.c.id.desc())).mappings():
        rd = [dict(r) for r in c.execute(select(roster_day).where(roster_day.c.rw == w["id"])).mappings()]
        st = steps.of("roster", str(w["id"]))
        if not (w["by_id"] == x.id or st["ap"] or any(r["emp_id"] in x.scope for r in rd)):
            continue
        by: dict = {}
        for r in rd:
            by.setdefault(r["emp_id"], {})[r["d"]] = r["code"]
        weeks.append(dict(id=w["id"], ws=w["ws"], status=w["status"], by=w["by_id"], at=w["at"], appr=w["appr_id"], decided=w["decided_at"],
                          reason=w["reason"], mine=w["by_id"] == x.id, days=by, **st))
    return {"rost": dict(start=start, plan=plan, flex=flex, weeks=weeks,
                         canPlan=any(v["planner"] for v in flex.values()))}


flow.KINDS["roster"] = ("Weekly Roster", [["Reporting Manager", 2]], "att-daily", "Reporting Manager", "Roster in force")
flow.HOOK["roster"] = _hook
ACTIONS = {"roster.save": save, "roster.withdraw": withdraw}
