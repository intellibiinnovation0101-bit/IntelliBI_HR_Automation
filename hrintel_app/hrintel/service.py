"""What the screens can do. Every action takes the caller's Ctx, checks it, writes, and leaves an audit entry."""
from __future__ import annotations

import datetime as dt
import math

from sqlalchemy import and_, delete, func, insert, select, update

from . import clock, compoff, memo
from .brand import brand_name
from .access import ROLES, Ctx, Forbidden, Refuse
from .attendance import Shifts, coverage, holidays, process, put_setting, settled, weekly
from .engine import assess, compute_day, week_start
from .rules import RANK, Rules, text_of
from .schema import (app_user, attendance_day, audit_log, emp_place, employee, employee_history, employee_salary,
                     employee_sensitive, holiday, holiday_cal, leave_app, leave_ledger, leave_type, policy_ack,
                     comp_off, regularization, rule, rule_version, shift, shift_alloc)
from .security import SETUP_HOURS, new_setup_code

SENSITIVE = ("pan", "uan", "pf_no", "esic", "bank_name", "bank_account", "ifsc")
REG_KINDS = ["Missing Punch-In", "Missing Punch-Out", "Incorrect Punch-In", "Incorrect Punch-Out",
             "Incorrect Attendance Status", "Other Approved Reason"]
STATUSES = ["Active", "Probation", "Notice Period", "Relieved"]
TYPES = ["Full-Time", "Intern", "Contract"]
DAYN = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
LEVEL_FIELD = {"Branch": "branch", "Department": "dept", "Designation": "desig", "Employee": "id"}
PRIVATE = {"dob", "phone", "personal_email", "emg_name", "emg_rel", "emg_phone"}


# ── helpers ─────────────────────────────────────────────────────────────────
def audit(x, act: str, rec: str, was="—", now="—", emp: str = "") -> None:
    x.c.execute(insert(audit_log).values(at=clock.stamp(), by_id=x.id, by_name=x.me["name"], act=act, rec=rec[:300],
                                         was=str(was)[:500], now=str(now)[:500], emp_id=emp))


def txt(d: dict, k: str, label: str = "", least: int = 0, most: int = 200) -> str:
    v = str(d.get(k) or "").strip()
    if len(v) < least:
        raise Refuse(f"Enter {label}." if least < 2 else f"Enter {label} of at least {least} characters.", k)
    if len(v) > most:
        raise Refuse(f"Use at most {most} characters.", k)
    return v


def date(d: dict, k: str, label: str, need: bool = True) -> str:
    v = str(d.get(k) or "").strip()
    if not v and not need:
        return ""
    try:
        if dt.date.fromisoformat(v).isoformat() == v and "1900" < v < "2100":
            return v
    except ValueError:
        pass
    raise Refuse(f"Enter {label} as a valid date.", k)


def minutes(d: dict, k: str):
    v = str(d.get(k) or "").strip()
    if not v:
        return None
    try:
        t = dt.time.fromisoformat(v)
    except ValueError:
        raise Refuse("Enter a valid time.", k) from None
    return t.hour * 60 + t.minute


def number(d: dict, k: str, low: float, high: float):
    v = d.get(k)
    if v in (None, ""):
        return None
    try:
        n = float(str(v).replace(",", "").replace("₹", ""))
    except ValueError:
        n = math.nan
    if not low <= n <= high:                         # also refuses NaN
        raise Refuse(f"Enter a number from {low:g} to {high:g}.", k)
    return n


def hm(m) -> str:
    return "—" if m is None else f"{m // 60:02d}:{m % 60:02d}"


def next_id(c, table, prefix: str) -> str:
    ids = [r[0] for r in c.execute(select(table.c.id).where(table.c.id.like(prefix + "-%")))]
    nums = [int(i.split("-")[1]) for i in ids if i.split("-")[1].isdigit()]
    return f"{prefix}-{max(nums, default=0) + 1:04d}"


def one(c, table, key) -> dict:
    r = c.execute(select(table).where(table.c.id == key)).mappings().first()
    if not r:
        raise Refuse("This record no longer exists.")
    return dict(r)


# ── leave ───────────────────────────────────────────────────────────────────
def ledger_add(c, emp: str, d: str, kind: str, qty: float, note: str, key: str) -> bool:
    if c.execute(select(leave_ledger.c.id).where(leave_ledger.c.key == key)).first():
        return False
    c.execute(insert(leave_ledger).values(emp_id=emp, d=d, kind=kind, qty=qty, note=note, key=key))
    return True


def leave_opening(x: Ctx, d: dict):
    """HR sets or corrects an opening Earned Leave balance: the balance at the start of a month, before that month's
    credit. Earlier monthly credits are dropped (they are inside the balance); later ones stay or are credited as usual."""
    x.need("empEdit")
    e = x.people.get(str(d.get("id") or ""))
    if not e:
        raise Refuse("Select the employee.")
    qty = number(d, "opening", 0, 365)
    if qty is None:
        raise Refuse("Enter the opening leave balance.", "opening")
    on = max(date(d, "opening_on", "the month of the balance")[:7] + "-01", e["doj"])
    key = f"OPEN:{e['id']}"
    old = x.c.execute(select(leave_ledger).where(leave_ledger.c.key == key)).mappings().first()
    if old:
        x.c.execute(update(leave_ledger).where(leave_ledger.c.id == old["id"]).values(qty=qty, d=on))
    else:
        ledger_add(x.c, e["id"], on, "Opening", qty, "Opening balance", key)
    x.c.execute(delete(leave_ledger).where(leave_ledger.c.emp_id == e["id"], leave_ledger.c.kind == "Credit", leave_ledger.c.d < on[:7] + "-01"))
    accrue(x.c)
    audit(x, "Changed opening leave balance", f"Employee {e['id']}", f"{old['qty']:g} from {old['d']}" if old else "—", f"{qty:g} from {on}", e["id"])
    return "Opening leave balance saved."


def accrue(c) -> int:
    """Earned Leave on the 1st of every month since the opening balance, once per employee and month."""
    R, today, n = Rules(c), clock.today(), 0
    opening = {e: d for e, d in c.execute(select(leave_ledger.c.emp_id, leave_ledger.c.d).where(leave_ledger.c.kind == "Opening"))}
    for e in c.execute(select(employee)).mappings().all():
        if e["type"] == "Intern" or e["id"] not in opening:
            continue
        m = max(opening[e["id"]][:7], e["doj"][:7]) + "-01"
        while m <= min(today, e["lwd"] or today):
            n += ledger_add(c, e["id"], m, "Credit", R.value("elPerMonth", m, dict(e)), "Earned Leave credit", f"EL:{e['id']}:{m[:7]}")
            m = clock.add_months(m, 1)
    return n


def balances(c, ids) -> dict:
    year = clock.today()[:4]
    out = {i: dict(open=0, credited=0, availed=0, pending=0, lwp=0, avail=0) for i in ids}
    for r in c.execute(select(leave_ledger)).mappings():
        b = out.get(r["emp_id"])
        if b is None:
            continue
        b["avail"] += r["qty"]
        if r["d"] < year + "-01-01" or r["kind"] == "Opening":
            b["open"] += r["qty"]
        elif r["kind"] == "Credit":
            b["credited"] += r["qty"]
        else:
            b["availed"] -= r["qty"]
    for a in c.execute(select(leave_app)).mappings():
        b = out.get(a["emp_id"])
        if b is None:
            continue
        if a["status"] == "Pending" and a["type"] == "EL":
            b["pending"] += a["days"]
        if a["type"] == "LWP" and a["status"] in ("Approved", "Cancellation Requested") and a["d1"][:4] == year:
            b["lwp"] += a["days"]
    return out


def leave_days(c, emp: dict, d1: str, d2: str, half: bool) -> float:
    S, H = Shifts(c), holidays(c)
    n = sum(1 for d in clock.days(d1, d2) if clock.weekday(d) not in S.of(emp, d).off and d not in H)
    return n - 0.5 if half and n else n


def leave_apply(x: Ctx, d: dict):
    e = x.me
    t = x.c.execute(select(leave_type).where(leave_type.c.code == d.get("type"), leave_type.c.status == "Active")).mappings().first()
    if not t:
        raise Refuse("Select a leave type.", "type")
    a, b = date(d, "d1", "the start date"), date(d, "d2", "the end date")
    half, why = bool(d.get("half")), txt(d, "reason", "a reason", 5, 500)
    if b < a:
        raise Refuse("The end date cannot be before the start date.", "d2")
    if (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days > 200:
        raise Refuse("The period is too long.", "d2")
    if half and a != b:
        raise Refuse("A half day is for a single date.", "d2")
    if a < e["doj"] or e["lwd"] and b > e["lwd"]:
        raise Refuse("The dates are outside your employment period.", "d1")
    clash = x.c.execute(select(leave_app).where(
        leave_app.c.emp_id == x.id, leave_app.c.status.in_(("Pending", "Approved", "Cancellation Requested")),
        leave_app.c.d1 <= b, leave_app.c.d2 >= a)).mappings().first()
    if clash:
        raise Refuse(f"These dates overlap with {clash['id']}.", "d1")
    n = leave_days(x.c, e, a, b, half)
    if n <= 0:
        raise Refuse("The selected period has no working days.", "d2")
    if t["code"] == "EL":
        bal = balances(x.c, [x.id])[x.id]
        free = bal["avail"] - bal["pending"]
        if n > free:
            raise Refuse(f"Only {max(free, 0):g} day(s) are available. Choose Leave Without Pay or change the dates.", "type")
    if t["code"] == "CO":
        bal = compoff.balances(x.c, [x.id])[x.id]
        free = bal["avail"] - bal["pending"]
        if n > free:
            raise Refuse(f"Only {max(free, 0):g} day(s) of Compensatory Off are available. Compensatory Off is earned by working on a holiday.", "type")
    appr = x.first_approver(x.id)
    if not appr:
        raise Refuse("No approver is set for you. Ask HR to set your reporting manager.")
    lid = next_id(x.c, leave_app, "LV")
    x.c.execute(insert(leave_app).values(id=lid, emp_id=x.id, type=t["code"], d1=a, d2=b, half=half, days=n, reason=why,
                                         status="Pending", on=clock.today(), approver=appr))
    audit(x, "Created", f"Leave {lid}", now=f"{n:g} day(s) · {t['name']}", emp=x.id)
    return f"Leave application {lid} submitted to {x.name(appr)} for {n:g} day(s)."


def leave_decide(x: Ctx, d: dict):
    a, ok = one(x.c, leave_app, d.get("id")), bool(d.get("ok"))
    if not x.may_decide(a):
        raise Forbidden("This request is not assigned to you.")
    if a["status"] not in ("Pending", "Cancellation Requested"):
        raise Refuse(f"This application is already {a['status'].lower()}.")
    note = txt(d, "reason", "a reason", 0 if ok else 1, 500)
    cancel, emp, days = a["status"] == "Cancellation Requested", x.people[a["emp_id"]], a["days"]
    status = ("Cancelled" if ok else "Approved") if cancel else ("Approved" if ok else "Rejected")
    if ok and not cancel:
        days = leave_days(x.c, emp, a["d1"], a["d2"], a["half"])      # a holiday may have been published since
        if a["type"] == "EL":
            if days > balances(x.c, [emp["id"]])[emp["id"]]["avail"]:
                raise Refuse("The Earned Leave balance no longer covers this application.")
            ledger_add(x.c, emp["id"], a["d1"], "Debit", -days, f"Earned Leave · {a['id']}", f"LV:{a['id']}")
        elif a["type"] == "CO" and days > compoff.balances(x.c, [emp["id"]])[emp["id"]]["avail"]:
            raise Refuse("The Compensatory Off balance no longer covers this application.")
    if ok and cancel and a["type"] == "EL":
        ledger_add(x.c, emp["id"], a["d1"], "Debit", days, f"Leave cancelled · {a['id']}", f"LVX:{a['id']}")
    x.c.execute(update(leave_app).where(leave_app.c.id == a["id"]).values(
        status=status, days=days, decided_by=x.id, decided_at=clock.stamp(), decision_note=note))
    process(x.c, [emp["id"]], a["d1"], a["d2"])
    audit(x, "Approved" if ok else "Rejected", f"Leave {a['id']}" + (" cancellation" if cancel else ""), a["status"],
          f"{status}{' · ' + note if note else ''}", emp["id"])
    if cancel:
        return "Leave cancelled. Balance and attendance restored." if ok else "Cancellation refused. The leave stays approved."
    return "Leave approved. Balance and attendance updated." if ok else "Leave rejected."


def leave_cancel(x: Ctx, d: dict):
    a = one(x.c, leave_app, d.get("id"))
    if a["emp_id"] != x.id:
        raise Forbidden("Only the applicant can ask for a cancellation.")
    if a["status"] == "Pending":
        x.c.execute(update(leave_app).where(leave_app.c.id == a["id"]).values(status="Cancelled"))
        audit(x, "Withdrew", f"Leave {a['id']}", "Pending", "Cancelled", x.id)
        return "Application withdrawn."
    if a["status"] != "Approved" or a["d1"] <= clock.today():
        raise Refuse("Only approved leave that has not started can be cancelled.")
    why = txt(d, "reason", "a reason", 1, 500)
    x.c.execute(update(leave_app).where(leave_app.c.id == a["id"]).values(status="Cancellation Requested", decision_note=why))
    audit(x, "Requested cancellation", f"Leave {a['id']}", "Approved", why, x.id)
    return "Cancellation request sent to the approver."


def ledger(x: Ctx, emp_id: str) -> list:
    x.need_scope(emp_id)
    run, out = 0, []
    for r in x.c.execute(select(leave_ledger).where(leave_ledger.c.emp_id == emp_id).order_by(leave_ledger.c.d, leave_ledger.c.id)).mappings():
        run += r["qty"]
        out.append([r["d"], r["note"], r["qty"] if r["qty"] > 0 else "", -r["qty"] if r["qty"] < 0 else "", run])
    return out


# ── regularization ──────────────────────────────────────────────────────────
def reg_create(x: Ctx, d: dict):
    day = date(d, "d", "the attendance date")
    if day > clock.today():
        raise Refuse("The date is in the future.", "d")
    if d.get("kind") not in REG_KINDS:
        raise Refuse("Select the correction type.", "kind")
    i, o = minutes(d, "req_in"), minutes(d, "req_out")
    if i is None and o is None:
        raise Refuse("Enter the requested in-time or out-time.", "req_in")
    rec = x.c.execute(select(attendance_day).where(attendance_day.c.emp_id == x.id, attendance_day.c.d == day)).mappings().first()
    if not rec or rec["st"] in ("Weekly Off", "Holiday", "On Leave"):
        raise Refuse("There is no working day to correct on this date.", "d")
    a, b = i if i is not None else rec["in_m"], o if o is not None else rec["out_m"]
    if a is not None and b is not None and b <= a:
        raise Refuse("The out-time must be after the in-time.", "req_out")
    why = txt(d, "reason", "a reason", 10, 500)
    if x.c.execute(select(regularization.c.id).where(regularization.c.emp_id == x.id, regularization.c.d == day,
                                                     regularization.c.status == "Pending")).first():
        raise Refuse("A request for this date is already pending.", "d")
    R = Rules(x.c)
    most, limit = R.approved("regMax", day, x.me), R.approved("regDays", day, x.me)
    if most is not None and x.c.execute(select(func.count()).select_from(regularization).where(
            regularization.c.emp_id == x.id, regularization.c.d.like(day[:7] + "-%"), regularization.c.status != "Rejected")).scalar() >= most:
        raise Refuse(f"At most {most:g} request(s) per month are allowed.", "d")
    if limit is not None and leave_days(x.c, x.me, clock.add_days(day, 1), clock.today(), False) > limit:
        raise Refuse(f"A request must be submitted within {limit:g} working days.", "d")
    appr = x.first_approver(x.id)
    if not appr:
        raise Refuse("No approver is set for you. Ask HR to set your reporting manager.")
    rid = next_id(x.c, regularization, "RG")
    x.c.execute(insert(regularization).values(id=rid, emp_id=x.id, d=day, kind=d["kind"], req_in=i, req_out=o, reason=why,
                                              status="Pending", on=clock.today(), approver=appr))
    audit(x, "Created", f"Regularization {rid}", now=f"{d['kind']} · {day}", emp=x.id)
    return f"Request {rid} submitted to {x.name(appr)}."


def reg_decide(x: Ctx, d: dict):
    r, ok = one(x.c, regularization, d.get("id")), bool(d.get("ok"))
    if not x.may_decide(r):
        raise Forbidden("This request is not assigned to you.")
    if r["status"] != "Pending":
        raise Refuse(f"This request is already {r['status'].lower()}.")
    note = txt(d, "reason", "a reason", 0 if ok else 1, 500)
    x.c.execute(update(regularization).where(regularization.c.id == r["id"]).values(
        status="Approved" if ok else "Rejected", decided_by=x.id, decided_at=clock.stamp(), decision_note=note))
    if ok:
        process(x.c, [r["emp_id"]], r["d"], r["d"])
    audit(x, "Approved" if ok else "Rejected", f"Regularization {r['id']}", "Pending",
          "Attendance recalculated · original record preserved" if ok else note, r["emp_id"])
    return "Approved. Attendance recalculated and the original record preserved." if ok else "Request rejected."


def co_decide(x: Ctx, d: dict):
    """The Reporting Manager approves or rejects a Compensatory Off claim; an approval credits the days to the employee."""
    r, ok = one(x.c, comp_off, d.get("id")), bool(d.get("ok"))
    if not x.may_decide(r):
        raise Forbidden("This request is not assigned to you.")
    if r["status"] != "Pending":
        raise Refuse(f"This claim is already {r['status'].lower()}.")
    note = txt(d, "reason", "a reason", 0 if ok else 1, 500)
    x.c.execute(update(comp_off).where(comp_off.c.id == r["id"]).values(
        status="Credited" if ok else "Rejected", decided_by=x.id, decided_at=clock.stamp(), decision_note=note))
    audit(x, "Approved" if ok else "Rejected", f"Compensatory Off {r['id']}", "Pending",
          f"{r['days']:g} day(s) credited for {r['d']}" if ok else note, r["emp_id"])
    return f"Approved. {r['days']:g} day(s) of Compensatory Off credited." if ok else "Claim rejected."


# ── delegate and escalate a pending leave or regularization ─────────────────
def _request(x: Ctx, d: dict):
    table = {"LV": leave_app, "RG": regularization}.get(str(d.get("id"))[:2])
    if table is None:
        raise Refuse("This task cannot be moved.")
    r = one(x.c, table, d["id"])
    if not x.may_decide(r) or r["status"] not in ("Pending", "Cancellation Requested"):
        raise Forbidden("This request is not assigned to you.")
    return table, r


def task_delegate(x: Ctx, d: dict):
    table, r = _request(x, d)
    to = x.people.get(str(d.get("to")))
    if not to or to["status"] == "Relieved" or to["id"] in (r["emp_id"], r["approver"]):
        raise Refuse("Select another approver.", "to")
    if not (x.reports.get(to["id"]) or to["id"] in x.holders("HR Head") + x.holders("Director")):
        raise Refuse("This person is not an approver.", "to")
    x.c.execute(update(table).where(table.c.id == r["id"]).values(approver=to["id"]))
    audit(x, "Delegated task", r["id"], x.name(r["approver"]), to["name"], r["emp_id"])
    return f"Task delegated to {to['name']}."


def task_escalate(x: Ctx, d: dict):
    table, r = _request(x, d)
    why = txt(d, "reason", "a reason", 1, 500)
    up = [x.people.get(r["approver"], {}).get("mgr")] + x.holders("HR Head") + x.holders("Director")
    to = next((u for u in up if u and u not in (r["approver"], r["emp_id"])), "")
    if not to:
        raise Refuse("There is no higher approver to escalate to.")
    x.c.execute(update(table).where(table.c.id == r["id"]).values(approver=to))
    audit(x, "Escalated task", r["id"], x.name(r["approver"]), f"{x.name(to)} · {why}", r["emp_id"])
    return f"Task escalated to {x.name(to)}."


# ── employees ───────────────────────────────────────────────────────────────
def history(x, emp: str, eff: str, kind: str, detail: str) -> None:
    x.c.execute(insert(employee_history).values(emp_id=emp, eff=eff, kind=kind, detail=detail[:400], by_id=x.id, at=clock.stamp()))


def _check_employee(x: Ctx, d: dict, old: dict | None) -> dict:
    eid = old["id"] if old else ""
    v = dict(name=brand_name(txt(d, "name", "the employee name", 1)), dept=txt(d, "dept", "the department", 1),
             desig=txt(d, "desig", "the designation", 1), branch=txt(d, "branch"), doj=date(d, "doj", "the joining date"),
             type=d.get("type") or "Full-Time", email=txt(d, "email").lower(), personal_email=txt(d, "personal_email").lower(),
             phone=txt(d, "phone", most=40), dob=date(d, "dob", "the date of birth", False),
             lwd=date(d, "lwd", "the last working date", False), mgr=str(d.get("mgr") or ""), bio=txt(d, "bio", most=40) or None,
             emg_name=txt(d, "emg_name"), emg_rel=txt(d, "emg_rel", most=60), emg_phone=txt(d, "emg_phone", most=40))
    if "@" in v["name"]:
        raise Refuse("Enter the employee's name, not an e-mail address.", "name")
    if v["type"] not in TYPES:
        raise Refuse("Select the employment type.", "type")
    prob_end = clock.add_months(v["doj"], int(Rules(x.c).value("probMonths", clock.today())))
    v["status"] = d.get("status") or ("Probation" if v["type"] != "Intern" and prob_end > clock.today() else "Active")
    if v["status"] not in STATUSES:
        raise Refuse("Select the employment status.", "status")
    for k in ("email", "personal_email"):
        if v[k] and ("@" not in v[k] or " " in v[k]):
            raise Refuse("Enter a valid e-mail address.", k)
    if v["lwd"] and v["lwd"] < v["doj"]:
        raise Refuse("The last working date is before the joining date.", "lwd")
    if v["status"] == "Relieved" and not v["lwd"]:
        raise Refuse("Enter the last working date of a relieved employee.", "lwd")
    for o in x.people.values():
        if o["id"] == eid:
            continue
        if v["bio"] and o["bio"] == v["bio"]:
            raise Refuse(f"This Biometric ID is already mapped to {o['name']}.", "bio")
        if v["email"] and o["email"] == v["email"]:
            raise Refuse(f"This e-mail belongs to {o['name']}.", "email")
        if not old and o["name"].lower() == v["name"].lower() and not d.get("same_name_ok"):
            raise Refuse(f"An employee with this name already exists ({o['id']}). Check for a duplicate.", "name")
    if v["mgr"]:
        if v["mgr"] not in x.people:
            raise Refuse("Select the reporting manager.", "mgr")
        if eid and (v["mgr"] == eid or v["mgr"] in x.team(eid)):
            raise Refuse("An employee cannot report to themself or to someone in their own team.", "mgr")
    return v


def emp_save(x: Ctx, d: dict):
    x.need("empEdit")
    old = x.people.get(str(d.get("id") or ""))
    if d.get("id") and not old:
        raise Refuse("This record no longer exists.")
    v = _check_employee(x, dict(old, **d) if old else d, old)
    eff = date(d, "eff", "the effective date", False) or (clock.today() if old else v["doj"])
    if not old:
        eid = next_id(x.c, employee, "IBI")
        x.c.execute(insert(employee).values(id=eid, created_at=clock.stamp(), **v))
        history(x, eid, v["doj"], "Joined", f"Joined as {v['desig']} in {v['dept']}")
        on = date(d, "opening_on", "the opening balance date", False) or max(clock.today()[:7] + "-01", v["doj"])
        ledger_add(x.c, eid, on, "Opening", number(d, "opening", 0, 365) or 0, "Opening balance", f"OPEN:{eid}")
        audit(x, "Created", f"Employee {eid}", now=v["name"], emp=eid)
        x.people[eid] = dict(v, id=eid, confirm_on="", created_at=clock.stamp())
        x.scope.add(eid)
    else:
        eid = old["id"]
        ch = {k: (old[k], v[k]) for k in v if (old[k] or "") != (v[k] or "")}
        if not ch and d.get("ctc") in (None, ""):
            raise Refuse("Nothing was changed.")
        if old["status"] == "Probation" and v["status"] == "Active":
            v["confirm_on"] = eff
        if any(k in ch for k in ("dept", "desig", "branch")):     # past days keep the placement they had
            if not x.c.execute(select(emp_place.c.id).where(emp_place.c.emp_id == eid)).first():
                x.c.execute(insert(emp_place).values(emp_id=eid, eff="", dept=old["dept"], desig=old["desig"], branch=old["branch"]))
            x.c.execute(delete(emp_place).where(emp_place.c.emp_id == eid, emp_place.c.eff == eff))
            x.c.execute(insert(emp_place).values(emp_id=eid, eff=eff, dept=v["dept"], desig=v["desig"], branch=v["branch"]))
        x.c.execute(update(employee).where(employee.c.id == eid).values(**v))
        for k, kind in (("desig", "Designation Change"), ("dept", "Department Change"), ("mgr", "Reporting Manager Change"), ("status", "Status Change")):
            if k in ch:
                a, b = (x.name(z) if k == "mgr" else z or "—" for z in ch[k])
                history(x, eid, eff, kind, f"{a} to {b}")
        if ch:                                       # personal values are named in the log, not copied into it
            audit(x, "Updated", f"Employee {eid}", " · ".join(f"{k}: {'…' if k in PRIVATE else a or '—'}" for k, (a, _) in ch.items()),
                  " · ".join(f"{k}: {'changed' if k in PRIVATE else b or '—'}" for k, (_, b) in ch.items()), eid)
        if v["status"] == "Relieved":
            x.c.execute(update(app_user).where(app_user.c.emp_id == eid).values(active=False))
    if d.get("ctc") not in (None, ""):
        salary_set(x, dict(id=eid, ctc=d["ctc"], eff=eff, reason=d.get("ctc_reason") or ("Revision" if old else "Joining salary")))
    accrue(x.c)
    process(x.c, [eid])
    return dict(message=f"Employee {eid} {'updated' if old else 'created'}.", id=eid)


def salary_set(x: Ctx, d: dict):
    x.need("salaryEdit")
    e = x.need_scope(str(d.get("id")))
    n = number(d, "ctc", 1, 100_000_000)
    if n is None:
        raise Refuse("Enter the annual CTC.", "ctc")
    eff = date(d, "eff", "the effective date")
    x.c.execute(insert(employee_salary).values(emp_id=e["id"], eff=eff, ctc=round(n), reason=txt(d, "reason", "the reason", 1),
                                               by_id=x.id, at=clock.stamp()))
    audit(x, "Salary recorded", f"Employee {e['id']}", now=f"Effective {eff} (amount restricted)", emp=e["id"])
    return "Salary saved."


def sensitive_save(x: Ctx, d: dict):
    x.need("sensEdit")
    e = x.need_scope(str(d.get("id")))
    vals = {k: txt(d, k) for k in SENSITIVE if str(d.get(k) or "").strip()}
    if not vals:
        raise Refuse("Enter at least one value.")
    enc, t = {k: x.keys.encrypt(v) for k, v in vals.items()}, employee_sensitive
    if x.c.execute(select(t.c.emp_id).where(t.c.emp_id == e["id"])).first():
        x.c.execute(update(t).where(t.c.emp_id == e["id"]).values(**enc))
    else:
        x.c.execute(insert(t).values(emp_id=e["id"], **enc))
    audit(x, "Updated sensitive fields", f"Employee {e['id']}", now=", ".join(vals), emp=e["id"])
    return "Saved. The values are stored encrypted."


def masked(x: Ctx, emp_id: str) -> dict:
    x.need_scope(emp_id)
    if not (x.can["sensitive"] or emp_id == x.id):
        raise Forbidden("Your role does not include these fields.")
    r = x.c.execute(select(employee_sensitive).where(employee_sensitive.c.emp_id == emp_id)).mappings().first()
    out = {}
    for k in SENSITIVE:
        v = x.keys.decrypt(r[k]) if r and r[k] else ""
        out[k] = v if k == "bank_name" else "X" * (len(v) - 4) + v[-4:] if len(v) > 4 else "X" * len(v)
    return out


def reveal(x: Ctx, d: dict):
    e, k = x.need_scope(str(d.get("id"))), d.get("field")
    if not (x.can["sensitive"] or e["id"] == x.id) or k not in SENSITIVE:
        raise Forbidden("Your role does not include this field.")
    why = txt(d, "reason", "the reason for access", 1, 300)
    audit(x, "Viewed sensitive field", f"Employee {e['id']} · {k}", now=f"Reason: {why}", emp=e["id"])
    enc = x.c.execute(select(employee_sensitive.c[k]).where(employee_sensitive.c.emp_id == e["id"])).scalar()
    return dict(message="Access recorded.", value=x.keys.decrypt(enc or "") or "Not recorded")


def bio_map(x: Ctx, d: dict):
    x.need("bioMap")
    bio, e = txt(d, "bio", "the Biometric ID", 1, 40), x.need_scope(str(d.get("emp")))
    used = next((o for o in x.people.values() if o["bio"] == bio and o["id"] != e["id"]), None)
    if used:
        raise Refuse(f"This Biometric ID is already mapped to {used['name']}.")
    x.c.execute(update(employee).where(employee.c.id == e["id"]).values(bio=bio))
    audit(x, "Mapped Biometric ID", f"Employee {e['id']}", e["bio"] or "—", bio, e["id"])
    n = process(x.c, [e["id"]])
    return f"Device user {bio} is now {e['name']}. {n} attendance day(s) calculated."


# ── holidays ────────────────────────────────────────────────────────────────
def _cal(x: Ctx, d: dict, edit: bool = False):
    r = x.c.execute(select(holiday_cal).where(holiday_cal.c.year == d.get("year"))).mappings().first()
    if not r:
        raise Refuse("This calendar does not exist.")
    if edit:
        x.need("holEdit")
        if r["stage"] != 0:
            raise Refuse("The calendar can only be edited while it is a draft.")
    return r


def hol_save(x: Ctx, d: dict):
    cal = _cal(x, d, True)
    day = date(d, "d", "the holiday date", False)
    if day and day[:4] != str(cal["year"]):
        raise Refuse(f"The date must be in {cal['year']}.", "d")
    if day and x.c.execute(select(holiday.c.id).where(holiday.c.d == day, holiday.c.id != (d.get("id") or 0))).first():
        raise Refuse("Another holiday is already on this date.", "d")
    v = dict(name=txt(d, "name", "the holiday name", 1), d=day, type=txt(d, "type", most=60) or "Festival",
             mand="Optional" if d.get("mand") == "Optional" else "Mandatory")
    if d.get("id"):
        x.c.execute(update(holiday).where(holiday.c.id == d["id"], holiday.c.year == cal["year"]).values(**v))
    else:
        x.c.execute(insert(holiday).values(year=cal["year"], **v))
    audit(x, "Saved holiday", f"Holiday Calendar {cal['year']}", now=f"{v['name']} · {day or 'date not set'}")
    return "Holiday saved."


def hol_remove(x: Ctx, d: dict):
    cal = _cal(x, d, True)
    h = one(x.c, holiday, d.get("id"))
    x.c.execute(delete(holiday).where(holiday.c.id == h["id"], holiday.c.year == cal["year"]))
    audit(x, "Removed holiday", f"Holiday Calendar {cal['year']}", h["name"])
    return "Holiday removed."


def hol_step(x: Ctx, d: dict):
    cal, y, step = _cal(x, d), d.get("year"), d.get("step")
    to = {"submit": 1, "approve": 2, "publish": 3, "return": 0}.get(step)
    x.need("holApprove" if step in ("approve", "return") else "holEdit")
    if to is None or cal["stage"] != (1 if to == 0 else to - 1):
        raise Refuse("The calendar is not at this step.")
    if to == 1:
        rows = x.c.execute(select(holiday).where(holiday.c.year == y)).mappings().all()
        miss = sum(not r["d"] for r in rows)
        if miss or not rows:
            raise Refuse(f"{miss} holiday(s) have no date yet. Set every date or remove the row first." if rows else "Add the holidays first.")
    if to == 2 and cal["by_id"] == x.id and not director(x):
        raise Refuse("The calendar must be approved by someone other than the person who submitted it.")
    who = {1: {"by_id": x.id}, 2: {"appr_id": x.id}}.get(to, {})
    x.c.execute(update(holiday_cal).where(holiday_cal.c.year == y).values(stage=to, **who))
    label = ["Returned to draft", "Submitted for review", "Approved", "Published"][to]
    audit(x, label + (" (own submission)" if to == 2 and cal["by_id"] == x.id else ""), f"Holiday Calendar {y}")
    if to == 3:
        process(x.c, None, f"{y}-01-01", f"{y}-12-31")
    return f"Holiday Calendar {y}: {label.lower()}."


# ── rules and shifts: proposed by HR or Finance, approved by the Director ───
def director(x: Ctx) -> bool:
    """The Director may approve a configuration change (shift, rule, holiday calendar) that they proposed
    themselves; the audit log marks it as their own. Everyone else needs a second person."""
    return "Director" in x.roles


def _target(x: Ctx, level: str, target: str, key: str) -> str:
    if level not in RANK:
        raise Refuse("Select the level.", key)
    f = LEVEL_FIELD.get(level)
    if f and target not in {e[f] for e in x.people.values()}:
        raise Refuse(f"Select the {level.lower()}.", "target")
    return target if f else ""


def rule_propose(x: Ctx, d: dict):
    r = one(x.c, rule, d.get("id"))
    if not (x.can["ruleHR"] or x.can["rulePay"] and r["cat"] == "Payroll"):
        raise Forbidden("Your role does not include changing this rule.")
    num, text = None, ""
    if r["key"]:
        num = number(d, "num", 0, 100000)
        if num is None:
            raise Refuse("Enter the new value.", "num")
        if r["key"] in ("hoursPerDay", "payDays", "probMonths", "hoursPerWeek") and num <= 0:
            raise Refuse("The value must be more than zero.", "num")
    else:
        text = txt(d, "text", "the rule", 1, 300)
    scope = d.get("scope") or "Organization"
    target = _target(x, scope, str(d.get("target") or ""), "scope")
    eff, why = date(d, "eff", "the effective date"), txt(d, "reason", "the reason for the change", 5, 500)
    mine = rule_version.c.rule_id == r["id"]
    if x.c.execute(select(rule_version.c.id).where(mine, rule_version.c.status == "Pending Approval")).first():
        raise Refuse("A change of this rule is already waiting for approval.")
    ver = (x.c.execute(select(func.max(rule_version.c.ver)).where(mine)).scalar() or 0) + 1
    x.c.execute(insert(rule_version).values(rule_id=r["id"], ver=ver, scope=scope, target=target, num=num, text=text, prio=10 * (RANK[scope] + 1),
                                            eff=eff, till="", status="Pending Approval", reason=why, by_id=x.id, at=clock.stamp()))
    audit(x, "Proposed rule change", f"{r['id']} · {r['name']}", now=f"{text_of(r['fmt'], num, text)} from {eff}")
    return "Sent to the Director for approval. The current value stays in force until then."


def rule_decide(x: Ctx, d: dict):
    x.need("approveRules")
    v, ok = one(x.c, rule_version, d.get("version")), bool(d.get("ok"))
    r = one(x.c, rule, v["rule_id"])
    this = rule_version.c.id == v["id"]
    if v["status"] not in ("Pending Approval", "Draft"):
        raise Refuse("This version is already decided.")
    if v["by_id"] == x.id and not director(x):
        raise Refuse("A rule must be approved by someone other than the person who proposed it.")
    if not ok:
        if v["status"] == "Draft":
            raise Refuse("A sample value cannot be rejected. Propose the correct value instead.")
        why = txt(d, "reason", "a reason", 1, 400)
        x.c.execute(update(rule_version).where(this).values(status="Rejected", appr_id=x.id, decided_at=clock.stamp(),
                                                            reason=f"{v['reason'][:90]} · Rejected: {why}"))
        audit(x, "Rejected rule", f"{r['id']} · {r['name']}", v["status"], why)
        return "Change rejected. The current value stays in force."
    same = and_(rule_version.c.rule_id == r["id"], rule_version.c.scope == v["scope"], rule_version.c.target == v["target"], rule_version.c.id != v["id"])
    x.c.execute(update(rule_version).where(same, rule_version.c.status == "Active").values(status="Superseded", till=clock.add_days(v["eff"], -1)))
    x.c.execute(update(rule_version).where(same, rule_version.c.status == "Draft").values(status="Replaced"))
    x.c.execute(update(rule_version).where(this).values(status="Active", ver=max(v["ver"], 1), appr_id=x.id, decided_at=clock.stamp()))
    audit(x, "Approved rule" + (" (own proposal)" if v["by_id"] == x.id else ""), f"{r['id']} · {r['name']}", v["status"], f"Active · {text_of(r['fmt'], v['num'], v['text'])} from {v['eff']}")
    if v["eff"] <= clock.today():
        process(x.c, None, v["eff"])
    return f"Rule {r['id']} is active from {dt.date.fromisoformat(v['eff']):%d %b %Y}."


SIMULATED = ("grace", "hoursPerDay", "halfDayBelow", "tolMin", "tolPerWeek", "fine", "esc", "payDays")


def _simulate(x: Ctx, ym: str, R: Rules) -> dict:
    t = dict(late=0, waived=0, fineN=0, fine=0, hrs=0, amt=0, esc=0)
    S, H, cover = Shifts(x.c), holidays(x.c), coverage(x.c)
    for e, rows in month_rows(x.c, ym).items():
        emp, recs = x.people[e], []
        for q in rows:
            reg = dict(id=q["reg_id"], req_in=q["in_m"], req_out=q["out_m"]) if q["reg_id"] else None
            lv = dict(id=q["leave_id"], half=q["st"] != "On Leave") if q["leave_id"] else None
            p = [int(z) for z in q["raw"].split(",") if z]
            v, ok = R.values(q["d"], emp), settled(cover, q["d"], S.of(emp, q["d"]))
            recs.append((q["d"], compute_day(q["d"], p, S.of(emp, q["d"]), v, H.get(q["d"], ""), lv, reg, ok), int(v["hoursPerDay"] * 60), ok))
        # the same week steps as the live calculation (concessions, then the weekly hours adjustment)
        days = [dict(r, d=d) for (d, _, _, _), r in zip(recs, weekly(S, emp, recs))]
        a = assess(days, ym, lambda z, emp=emp: R.values(z, emp), hourly_rate(x.c, emp, ym, R))
        t["late"] += sum(1 for q in days if q["late"] and q["d"].startswith(ym))
        t["fineN"] += sum(q["kind"] == "Fine" for q in a["rows"])
        t["amt"] += a["hrAmt"] or 0
        t["esc"] += a["escalate"]
        for k in ("waived", "fine", "hrs"):
            t[k] += a[k]
    if not x.can["pay"]:
        t["amt"] = None
    return t


def rule_simulate(x: Ctx, d: dict):
    """Re-runs a past month with another value, in memory. Nothing is stored."""
    if not set(x.letters) & set("DHF"):
        raise Forbidden("Your role does not include simulations.")
    r, num = one(x.c, rule, d.get("id")), number(d, "num", 0, 100000)
    ym = str(d.get("m") or clock.add_months(clock.today(), -1)[:7])
    date({"m": ym + "-01"}, "m", "the month")
    if r["key"] not in SIMULATED or num is None or r["key"] in ("hoursPerDay", "payDays") and num <= 0:
        raise Refuse("Enter a valid number for a rule that has a calculation.", "num")
    cur = Rules(x.c)
    return dict(message="", month=ym, now=cur.value(r["key"], ym + "-01"), new=num, a=_simulate(x, ym, cur),
                b=_simulate(x, ym, Rules(x.c, {r["key"]: num})))


def shift_propose(x: Ctx, d: dict):
    x.need("ruleHR")
    code = txt(d, "code", "a short code", 1, 20).upper()
    a, b = minutes(d, "start"), minutes(d, "end")
    if a is None or b is None or b <= a:
        raise Refuse("Enter a start time and a later end time.", "end")
    off = sorted({int(z) for z in d.get("off") or [] if str(z) in "0123456"})
    if len(off) > 6:
        raise Refuse("At least one day must be a working day.", "off")
    brk, eff = int(number(d, "brk", 0, 240) or 0), date(d, "eff", "the effective date")
    if x.c.execute(select(shift.c.id).where(shift.c.code == code, shift.c.status == "Pending Approval")).first():
        raise Refuse("A change of this shift is already waiting for approval.")
    x.c.execute(insert(shift).values(code=code, name=txt(d, "name", "the shift name", 1), start_m=a, end_m=b, brk=brk, off_days=",".join(map(str, off)),
                                     eff=eff, till="", status="Pending Approval", by_id=x.id, note=txt(d, "reason", "the reason", 5)))
    audit(x, "Proposed shift change", f"Shift {code}", now=f"{hm(a)} to {hm(b)} from {eff}")
    return "Sent to the Director for approval."


def shift_decide(x: Ctx, d: dict):
    x.need("approveRules")
    s, ok = one(x.c, shift, d.get("id")), bool(d.get("ok"))
    if s["status"] != "Pending Approval":
        raise Refuse("This change is already decided.")
    if s["by_id"] == x.id and not director(x):
        raise Refuse("A shift must be approved by someone other than the person who proposed it.")
    if ok:
        x.c.execute(update(shift).where(shift.c.code == s["code"], shift.c.status == "Active").values(status="Superseded", till=clock.add_days(s["eff"], -1)))
    x.c.execute(update(shift).where(shift.c.id == s["id"]).values(status="Active" if ok else "Rejected", appr_id=x.id))
    audit(x, ("Approved shift" + (" (own proposal)" if s["by_id"] == x.id else "")) if ok else "Rejected shift", f"Shift {s['code']}", "Pending Approval", "Active" if ok else "Rejected")
    if ok and s["eff"] <= clock.today():
        process(x.c, None, s["eff"])
    return "Shift approved." if ok else "Shift change rejected."


def shift_withdraw(x: Ctx, d: dict):
    """The person who proposed a shift takes the proposal back while it waits; the shift in force does not change."""
    s = one(x.c, shift, d.get("id"))
    if s["status"] != "Pending Approval":
        raise Refuse("This change is already decided.")
    if s["by_id"] != x.id:
        raise Forbidden("Only the person who proposed this shift can withdraw it.")
    x.c.execute(update(shift).where(shift.c.id == s["id"]).values(status="Withdrawn"))
    audit(x, "Withdrew shift proposal", f"Shift {s['code']}", "Pending Approval", "Withdrawn")
    return "Proposal withdrawn. The shift in force does not change."


def rule_withdraw(x: Ctx, d: dict):
    """The person who proposed a rule change takes it back while it waits; the value in force stays."""
    v = one(x.c, rule_version, d.get("version"))
    if v["status"] != "Pending Approval":
        raise Refuse("This change is already decided.")
    if v["by_id"] != x.id:
        raise Forbidden("Only the person who proposed this change can withdraw it.")
    x.c.execute(update(rule_version).where(rule_version.c.id == v["id"]).values(status="Withdrawn"))
    audit(x, "Withdrew rule change", f"Rule {v['rule_id']}", "Pending Approval", "Withdrawn")
    return "Change withdrawn. The current value stays in force."


CONC = (("late", "Late Arrival"), ("early", "Early Departure"))


def _concessions(d: dict) -> dict:
    """The two optional attendance concessions of an allocation: ticked ones need permitted minutes (1 to 240) and a
    weekly count (1 to 7); an unticked one is stored empty and the standard rules apply."""
    out = {}
    for k, name in CONC:
        if not d.get(k + "_on"):
            out[k + "_min"] = out[k + "_n"] = None
            continue
        for f, lo, hi, what in (("min", 1, 240, "Permitted Duration (Minutes)"), ("n", 1, 7, "Maximum Frequency (Times per Week)")):
            try:
                v = int(str(d.get(f"{k}_{f}", "")).strip())
            except ValueError:
                v = 0
            if not lo <= v <= hi:
                raise Refuse(f"{name}: {what} must be a whole number from {lo} to {hi}.", f"{k}_{f}")
            out[f"{k}_{f}"] = v
    return out


def _adjustment(d: dict) -> dict:
    """Weekly hours adjustment of an allocation: On, Off or not set (a wider allocation or the default decides), and an optional
    limit on the minutes one day may use."""
    v = str(d.get("wadj") if d.get("wadj") is not None else "").strip().lower()
    on = 1 if v in ("1", "on") else 0 if v in ("0", "off") else None
    mx = None
    if on and str(d.get("wadj_max") or "").strip():
        try:
            mx = int(str(d.get("wadj_max")).strip())
        except ValueError:
            mx = 0
        if not 1 <= mx <= 1440:
            raise Refuse("Maximum use per day must be a whole number of minutes from 1 to 1440, or empty for no limit.", "wadj_max")
    return dict(wadj=on, wadj_max=mx)


def adj_text(a: dict) -> str:
    return "not set" if a.get("wadj") is None else "off" if not a["wadj"] else "on" + (f", at most {a['wadj_max']} min a day" if a.get("wadj_max") else "")


def conc_text(a: dict) -> str:
    parts = [f"{name} {a[k + '_min']} min, {a[k + '_n']}/week" for k, name in CONC if a.get(k + "_min")]
    return "; ".join(parts) or "none"


def shift_allocate(x: Ctx, d: dict):
    """A new allocation, or a change of one (`id`): one that has not started is changed in place; one that has started
    ends the day before the new effective date and the changed allocation follows it, so past days never change."""
    x.need("ruleHR")
    old = one(x.c, shift_alloc, d.get("id")) if d.get("id") else None
    if old and old["till"] and old["till"] < clock.today():
        raise Refuse("This allocation has already ended. Allocate a new one instead.")
    level, code = str(d.get("level")), str(d.get("code") or "")
    target = _target(x, level, str(d.get("target") or ""), "level")
    if not x.c.execute(select(shift.c.id).where(shift.c.code == code, shift.c.status == "Active")).first():
        raise Refuse("Select an active shift.", "code")
    eff = date(d, "eff", "the effective date")
    if eff < clock.today():
        raise Refuse("An allocation starts today or later, so past attendance does not change.", "eff")
    till = date(d, "till", "the last day", False)
    if till and till < eff:
        raise Refuse("The last day cannot be before the effective date.", "till")
    timing = "Flexible" if d.get("timing") == "Flexible" else "Fixed"
    off_mode = d.get("off_mode") if d.get("off_mode") in ("Fixed", "Flexible") else "Shift"
    off = ""
    if off_mode != "Shift":
        off = str(d.get("off_day", ""))
        if off not in [str(i) for i in range(7)]:
            raise Refuse("Select the weekly off day." if off_mode == "Fixed" else "Select the usual weekly off day.", "off_day")
    vals = dict(level=level, target=target, code=code, eff=eff, till=till, timing=timing, off_mode=off_mode, off_days=off, by_id=x.id, at=clock.stamp(),
                **_concessions(d), **_adjustment(d))
    if old and old["eff"] >= clock.today():
        x.c.execute(update(shift_alloc).where(shift_alloc.c.id == old["id"]).values(**vals))
    else:
        if old:
            if (level, target) != (old["level"], old["target"]):
                raise Refuse("This allocation has started, so its level and who it applies to stay as they are. Allocate a new one for others.", "level")
            if not old["till"] or old["till"] >= eff:
                x.c.execute(update(shift_alloc).where(shift_alloc.c.id == old["id"]).values(till=clock.add_days(eff, -1)))
        x.c.execute(insert(shift_alloc).values(**vals))
    if old:
        audit(x, "Changed shift allocation", f"{old['level']} {x.name(old['target']) if old['level'] == 'Employee' else old['target'] or 'All employees'}",
              f"{old['code']} from {old['eff']}{' to ' + old['till'] if old['till'] else ''} · {old['timing'] or 'Fixed'}, weekly off {(old['off_mode'] or 'Shift').lower()} · concessions {conc_text(old)} · weekly adjustment {adj_text(old)}", f"{code} from {eff} · concessions {conc_text(vals)} · weekly adjustment {adj_text(vals)}")
    sched = ("roster" if timing == "Flexible" or off_mode == "Flexible" else "fixed") + f", weekly off {off_mode.lower()}" + (f" {DAYN[int(off)]}" if off else "")
    audit(x, "Allocated shift", f"{level} {x.name(target) if level == 'Employee' else target}", now=f"{code} from {eff}{' to ' + till if till else ''} · {sched} · concessions {conc_text(vals)} · weekly adjustment {adj_text(vals)}",
          emp=target if level == "Employee" else "")
    process(x.c, None, eff)
    msg = "Allocation changed." if old else "Shift allocated."
    if level in ("Organization", "Branch", "Department", "Designation"):
        S = Shifts(x.c)
        keep = [e["name"] for e in x.people.values() if e["status"] != "Relieved" and (level == "Organization" or e.get(LEVEL_FIELD[level]) == target)
                and (S.allocation(e, eff) or {}).get("level") in [k for k, v in RANK.items() if v > RANK[level]]]
        if keep:
            msg += f" {', '.join(keep[:6])}{' and others' if len(keep) > 6 else ''} keep{'s' if len(keep) == 1 else ''} their own allocation."
    return msg


def shift_alloc_delete(x: Ctx, d: dict):
    """Only an allocation that has not started can be deleted; the audit log keeps what it was."""
    x.need("ruleHR")
    a = one(x.c, shift_alloc, d.get("id"))
    if a["eff"] < clock.today():
        raise Refuse("This allocation has started, so past attendance depends on it. End it instead.")
    x.c.execute(delete(shift_alloc).where(shift_alloc.c.id == a["id"]))
    audit(x, "Deleted shift allocation", f"{a['level']} {x.name(a['target']) if a['level'] == 'Employee' else a['target'] or 'All employees'}",
          f"{a['code']} from {a['eff']} · {a['timing'] or 'Fixed'}, weekly off {(a['off_mode'] or 'Shift').lower()}", "Deleted", a["target"] if a["level"] == "Employee" else "")
    process(x.c, None, a["eff"])
    return "Allocation deleted."


def shift_retire(x: Ctx, d: dict):
    """Takes a shift out of use. One nobody ever used is removed; one used before stays in the history of past days."""
    x.need("ruleHR")
    s = one(x.c, shift, d.get("id"))
    code, today = s["code"], clock.today()
    if code == "GEN":
        raise Refuse("General is the default shift of everyone without an allocation, so it cannot be removed. Change its timings instead.")
    if s["status"] != "Active":
        raise Refuse("Only an active shift can be removed.")
    from .schema import roster_day, roster_week
    who = [a for a in x.c.execute(select(shift_alloc).where(shift_alloc.c.code == code)).mappings() if not a["till"] or a["till"] >= today]
    if who:
        names = ", ".join(f"{a['level']} {x.name(a['target']) if a['level'] == 'Employee' else a['target'] or 'All employees'}" for a in who[:4])
        raise Refuse(f"{s['name']} is still allocated ({names}). End or change those allocations first.")
    if x.c.execute(select(roster_day.c.id).join(roster_week, roster_week.c.id == roster_day.c.rw).where(
            roster_day.c.code == code, roster_day.c.d >= today, roster_week.c.status.in_(("Active", "Pending Approval")))).first():
        raise Refuse(f"{s['name']} is planned in a weekly roster from today on. Change those rosters first.")
    used = x.c.execute(select(attendance_day.c.d).where(attendance_day.c.shift == code).limit(1)).first()
    x.c.execute(update(shift).where(shift.c.code == code, shift.c.status.in_(("Active", "Pending Approval"))).values(status="Retired" if used else "Removed"))
    audit(x, "Removed shift", f"Shift {code}", "Active", "Retired (kept for past days)" if used else "Removed")
    return f"{s['name']} is no longer in use." + (" Past days that used it keep it." if used else "")


def shift_alloc_end(x: Ctx, d: dict):
    """Ends an allocation on a last day; from the next day the next most specific allocation applies."""
    x.need("ruleHR")
    a = one(x.c, shift_alloc, d.get("id"))
    till = date(d, "till", "the last day")
    if till < max(a["eff"], clock.add_days(clock.today(), -1)):
        raise Refuse("The last day is yesterday or later, so past attendance does not change.", "till")
    if a["till"] and a["till"] < clock.today():
        raise Refuse("This allocation has already ended.")
    x.c.execute(update(shift_alloc).where(shift_alloc.c.id == a["id"]).values(till=till))
    audit(x, "Ended shift allocation", f"{a['level']} {x.name(a['target']) if a['level'] == 'Employee' else a['target'] or 'All employees'}", a["till"] or "Open", till,
          a["target"] if a["level"] == "Employee" else "")
    process(x.c, None, clock.add_days(till, 1))
    return "Allocation ended."


# ── users and settings ──────────────────────────────────────────────────────
def user_save(x: Ctx, d: dict):
    """Creates or changes a login. The answer holds a one-time link; the person sets their own password with it."""
    x.need("users")
    e = x.people.get(str(d.get("id")))
    if not e:
        raise Refuse("Select the employee.", "id")
    email = txt(d, "email", "the login e-mail", 1).lower()
    roles = [r for r, _ in ROLES if r in (d.get("roles") or []) and r != "Employee"]
    if "@" not in email or x.c.execute(select(app_user.c.emp_id).where(app_user.c.email == email, app_user.c.emp_id != e["id"])).first():
        raise Refuse("Enter an e-mail address that no other login uses.", "email")
    active = bool(d.get("active", True))
    old = x.c.execute(select(app_user).where(app_user.c.emp_id == e["id"])).mappings().first()
    if active and e["status"] == "Relieved":
        raise Refuse("A relieved employee cannot have an active login.", "active")
    if old and "Super Admin" in old["roles"].split(",") and not (active and "Super Admin" in roles):
        if not [h for h in x.holders("Super Admin") if h != e["id"]]:
            raise Refuse("At least one active Super Admin must remain.", "roles")
    vals, code = dict(email=email, roles=",".join(roles), active=active), ""
    # 29-Dec-2026: one password per person. While the IntelliBI sign-in is on, HRIntel hands out no password of its own: the
    # person's one password is the IntelliBI one, and the server asks the sign-in service for that link after this is saved.
    sso, want = x.cfg.get("sso_mode", "off") != "off", bool(active and (not old or d.get("reset")))
    if want and not sso:
        code, h = new_setup_code()
        vals.update(setup_hash=h, setup_exp=int(clock.now().timestamp()) + SETUP_HOURS * 3600)
    if old:
        x.c.execute(update(app_user).where(app_user.c.emp_id == e["id"]).values(**vals))
    else:
        x.c.execute(insert(app_user).values(emp_id=e["id"], valid_from=0, **vals))
    was = (old["roles"] or "Employee") + ("" if old["active"] else " · disabled") if old else "—"
    now = (vals["roles"] or "Employee") + ("" if active else " · disabled") + (" · password link issued" if code else "")
    audit(x, "Changed login" if old else "Created login", f"User {email}", was, now, e["id"])
    out = dict(message="Login saved.", code=code, name=e["name"], id=e["id"], email=email)
    if sso:
        out["sso"] = ("reset" if old and d.get("reset") else "new") if want else ""
    return out


def user_sso_link(x: Ctx, d: dict):
    """29-Dec-2026: the Director sends a person their IntelliBI setup link, or resets their IntelliBI password, from the Users page.
    Only the check happens here; the server then asks the IntelliBI sign-in service (server._sso_link). A person without an HRIntel
    login may get the link too: HRIntel creates that login, with the Employee role, at the first sign-in."""
    x.need("users")
    if "Director" not in x.roles:
        raise Forbidden("Only the Director can send IntelliBI setup links.")
    if x.cfg.get("sso_mode", "off") == "off":
        raise Refuse("The IntelliBI sign-in is not switched on for HRIntel.")
    e = x.people.get(str(d.get("id")))
    if not e:
        raise Refuse("Select the employee.", "id")
    u = x.c.execute(select(app_user).where(app_user.c.emp_id == e["id"])).mappings().first()
    if u and not u["active"]:
        raise Refuse("This login is disabled. Make it active first.")
    if e["status"] == "Relieved":
        raise Refuse("A relieved employee cannot sign in.")
    return dict(message="", name=e["name"], id=e["id"], email=u["email"] if u else e["email"], sso="reset" if d.get("reset") else "new")


def user_clear_passwords(x: Ctx, d: dict):
    """29-Dec-2026 (the Director's decision): everyone signs in with IntelliBI, so HRIntel's own passwords and waiting HRIntel
    password links are removed. The emergency login keeps its password (config/sso.json "break_glass_ids", the Director), and so
    does the person doing this. The people concerned are signed out of HRIntel once and come back through the IntelliBI sign-in."""
    import time
    x.need("users")
    if "Director" not in x.roles:
        raise Forbidden("Only the Director can remove HRIntel passwords.")
    if x.cfg.get("sso_mode", "off") == "off":
        raise Refuse("The IntelliBI sign-in is not switched on for HRIntel, so HRIntel's own passwords are still needed.")
    keep = set(x.cfg.get("sso_keep") or []) | {x.id}
    rows = [dict(u) for u in x.c.execute(select(app_user).order_by(app_user.c.emp_id)).mappings() if (u["hash"] or u["setup_hash"]) and u["emp_id"] not in keep]
    for u in rows:                                    # valid_from + 1: a session made with the old password up to this very second ends too
        x.c.execute(update(app_user).where(app_user.c.emp_id == u["emp_id"]).values(hash="", setup_hash="", setup_exp=0, valid_from=int(time.time()) + 1))
        audit(x, "Removed HRIntel password", f"User {u['email']}", "Password set" if u["hash"] else "Password link issued", "IntelliBI sign-in only", u["emp_id"])
    if not rows:
        return "No HRIntel passwords are left to remove."
    return f"HRIntel passwords removed for {len(rows)} login(s). They sign in with IntelliBI from now on."


POLICIES = {"attendance-v1": "Attendance and Working Hours Policy", "comm-v1": "Internal Communication Policy"}


def acknowledge(x: Ctx, d: dict):
    key = str((d or {}).get("policy") or "attendance-v1")
    if key not in POLICIES:
        raise Refuse("This policy does not exist.")
    if not x.c.execute(select(policy_ack.c.at).where(policy_ack.c.emp_id == x.id, policy_ack.c.policy == key)).first():
        x.c.execute(insert(policy_ack).values(emp_id=x.id, policy=key, at=clock.stamp()))
        audit(x, "Acknowledged policy", POLICIES[key], emp=x.id)
    return "Acknowledgement recorded."


def time_format(x: Ctx, d: dict):
    if not (x.can["ruleHR"] or x.can["users"]):
        raise Forbidden("Your role does not include this setting.")
    put_setting(x.c, "time12", "1" if d.get("time12") else "")
    return "Time format changed."


def export_log(x: Ctx, d: dict):
    x.need("export")
    audit(x, "Exported", txt(d, "page", "the page", 1, 100), now=f"{int(number(d, 'rows', 0, 10**9) or 0)} row(s)")
    return ""


# ── attendance of a month, as one person may see it ─────────────────────────
def month_rows(c, ym: str, only: str = "") -> dict:
    """Day records of every week that touches the month (the weekly tolerance and the weekly hours need whole weeks).
    `only`: the records of that one employee."""
    def read() -> dict:
        out: dict = {}
        q = select(attendance_day).where(attendance_day.c.d >= week_start(ym + "-01"), attendance_day.c.d <= clock.add_days(week_start(clock.month_end(ym)), 6)).order_by(attendance_day.c.d)
        res = c.execute(q)
        keys = tuple(res.keys())
        at = keys.index("emp_id")
        for r in res:
            out.setdefault(r[at], []).append(dict(zip(keys, r)))
        return out
    # 29-Dec-2026 (speed): a month is read once per request (a review screen asked for the same month once per
    # evaluation). Every caller gets its own copy of the records, as before.
    return {e: [dict(r) for r in rows] for e, rows in memo.get(c, ("month_rows", ym), read).items() if not only or e == only}


def hourly_rate(c, emp: dict, ym: str, R: Rules):
    def read() -> dict:                      # 29-Dec-2026 (speed): the salary table once per request, not once per employee and month
        out: dict = {}
        for e, eff, i, amount in c.execute(select(employee_salary.c.emp_id, employee_salary.c.eff, employee_salary.c.id, employee_salary.c.ctc)):
            out.setdefault(e, []).append((eff, i, amount))
        return out
    last = clock.month_end(ym)
    ctc = max((r for r in memo.get(c, "salaries", read).get(emp["id"], ()) if r[0] <= last), default=(None, None, None))[2]
    v = R.values(ym + "-01", emp)
    return ctc / 12 / (v["payDays"] * v["hoursPerDay"]) if ctc else None


def month(x: Ctx, ym: str) -> dict:
    """Without pay access the deducted hours are shown but never the amount: it would give away the salary."""
    R, att, short = Rules(x.c), [], {}
    for e, rows in month_rows(x.c, ym).items():
        if e not in x.scope:
            continue
        emp = x.people[e]
        short[e] = assess(rows, ym, lambda d, emp=emp: R.values(d, emp), hourly_rate(x.c, emp, ym, R) if x.sees_pay(e) else None)
        for r in rows:
            o = {k: r[k] for k in ("d", "st", "work", "eff", "credit", "short", "late", "early", "src")}
            o.update(lc=r.get("late_c") or 0, ec=r.get("early_c") or 0, ern=r.get("earn") or 0, adj=r.get("adj") or 0,
                     lad=r.get("late_a") or 0, ead=r.get("early_a") or 0)
            o.update({"e": e, "in": r["in_m"], "out": r["out_m"], "sh": r["shift"], "raw": [int(z) for z in r["raw"].split(",") if z]})
            if r["reg_id"]:
                o["orig"] = {"in": r["orig_in"], "out": r["orig_out"], "st": r["orig_st"]}
            att.append(o)
    return dict(m=ym, att=att, short=short)


ACTIONS = {"leave.apply": leave_apply, "leave.decide": leave_decide, "leave.cancel": leave_cancel, "reg.create": reg_create,
           "reg.decide": reg_decide, "co.decide": co_decide, "task.delegate": task_delegate, "task.escalate": task_escalate, "emp.save": emp_save, "leave.opening": leave_opening,
           "emp.salary": salary_set, "emp.sensitive": sensitive_save, "emp.reveal": reveal, "bio.map": bio_map,
           "hol.save": hol_save, "hol.remove": hol_remove, "hol.step": hol_step, "rule.propose": rule_propose,
           "rule.decide": rule_decide, "rule.simulate": rule_simulate, "shift.propose": shift_propose,
           "shift.decide": shift_decide, "shift.withdraw": shift_withdraw, "rule.withdraw": rule_withdraw, "shift.allocate": shift_allocate, "shift.allocEnd": shift_alloc_end, "shift.allocDelete": shift_alloc_delete, "shift.retire": shift_retire, "user.save": user_save,
           "user.ssoLink": user_sso_link, "user.clearPasswords": user_clear_passwords,
           "policy.ack": acknowledge, "cfg.time": time_format, "export.log": export_log}
