"""
Salary structure, monthly payroll, incentives, salary slips and yearly statements.

HRIntel calculates and documents. It never pays anybody: the bank transfer happens outside, and no return is filed.
A month moves through STAGES; until Finance submits it every step calculates it again from the current records. From
the lock on, the stored lines are the payroll. Reopening keeps the locked version in payroll_archive.
"""
from __future__ import annotations

import json
import math

from sqlalchemy import delete, insert, select, update

from . import clock, documents, employee_import, flow, letters, memo
from .access import Ctx, Forbidden, Refuse
from .engine import assess
from .rules import RANK, Rules, applies
from .schema import (compliance, document, employee_salary, employee_sensitive, incentive, incentive_rule, leave_app, pay_adjust, pay_compare, pay_profile, payroll_archive,
                     payroll_line, payroll_run, regularization, salary_structure)
from .service import _target, audit, date, hourly_rate, month_rows, next_id, number, one, txt

STAGES = ["Attendance Finalization", "Leave Reconciliation", "Salary Calculation", "Incentive Calculation", "Finance Review", "Management Approval", "Payroll Lock",
          "Salary Slip Generation", "Publication"]
ADJUST = {"Reimbursement": 1, "Arrears": 1, "Other Earning": 1, "Loan Recovery": -1, "Other Deduction": -1}
MODES = {"percent": "Percentage of the achieved amount", "unit": "Amount per achieved unit", "fixed": "Fixed amount"}
FILINGS = [("TDS", "Tax Deducted At Source deposit", 7), ("PF", "Provident Fund payment and return", 15), ("ESIC", "ESIC payment", 15), ("PT", "Professional Tax", 0)]
COPY = {"Employee ID": "emp", "Net Payable": "net", "Remark": "note"}
INPUT = {"Employee ID": "emp", "Month": "ym", "Rule ID": "rule", "Target": "target", "Actual": "actual", "Basis": "basis"}


# ── structure ───────────────────────────────────────────────────────────────
def structure(c, emp: dict | None, on: str) -> dict:
    """The approved split of the salary for this employee; the sample one until a structure is approved."""
    # 29-Dec-2026 (speed): the structures are read once per request, not once per employee
    rows = memo.get(c, "structures", lambda: [dict(r) for r in c.execute(select(salary_structure).where(salary_structure.c.status.in_(("Active", "Superseded", "Draft")))).mappings()])
    mine = [r for r in rows if applies(r["scope"], r["target"], emp)]
    live = [r for r in mine if r["status"] != "Draft" and r["eff"] <= on and (not r["till"] or r["till"] >= on)]
    r = max(live, key=lambda z: (RANK[z["scope"]], z["eff"], z["id"])) if live else max(mine, key=lambda z: z["id"])
    return dict(r, parts=json.loads(r["parts"]))


def split(amount: float, parts: list) -> list:
    """Whole rupees that add up exactly; the last component takes the rounding."""
    out = [[n, round(amount * p / 100)] for n, p in parts[:-1]]
    return out + [[parts[-1][0], round(amount) - sum(a for _, a in out)]]


def str_propose(x: Ctx, d: dict):
    if not (x.can["ruleHR"] or x.can["rulePay"]):
        raise Forbidden("Your role does not include the salary structure.")
    parts = []
    for p in d.get("parts") or []:
        name = str(p[0]).strip()
        if name:
            parts.append([name[:60], number({"parts": p[1]}, "parts", 0.01, 100) or 0])
    if len(parts) < 2 or parts[0][0] != "Basic" or abs(sum(p for _, p in parts) - 100) > 0.001:
        raise Refuse("Start with Basic, use at least two components, and make the percentages add up to 100.", "parts")
    if len({n.lower() for n, _ in parts}) != len(parts):
        raise Refuse("Each component can appear once.", "parts")
    scope = d.get("scope") or "Organization"
    target, eff = _target(x, scope, str(d.get("target") or ""), "scope"), date(d, "eff", "the effective date")
    sid = next_id(x.c, salary_structure, "STR")
    x.c.execute(insert(salary_structure).values(id=sid, name=txt(d, "name", "the name", 2), scope=scope, target=target, eff=eff, till="", parts=json.dumps(parts), status="Pending Approval",
                                                by_id=x.id, at=clock.stamp(), reason=txt(d, "reason", "the reason", 5, 500)))
    s = flow.start(x, "structure", sid, f"{sid} · {d['name']}")
    audit(x, "Proposed salary structure", sid, now=" · ".join(f"{n} {p:g}%" for n, p in parts))
    return f"Structure {sid} sent to {x.name(s['approver'])} for approval."


def _str_hook(x, rec, event, step, d):
    if event == "step":
        return
    s = one(x.c, salary_structure, rec)
    if event == "approved":
        x.c.execute(update(salary_structure).where(salary_structure.c.status == "Active", salary_structure.c.scope == s["scope"], salary_structure.c.target == s["target"])
                    .values(status="Superseded", till=clock.add_days(s["eff"], -1)))
        if s["scope"] == "Organization":
            x.c.execute(update(salary_structure).where(salary_structure.c.status == "Draft").values(status="Replaced"))
    x.c.execute(update(salary_structure).where(salary_structure.c.id == rec).values(status="Active" if event == "approved" else "Rejected", appr_id=x.id))


def profile_save(x: Ctx, d: dict):
    """Which statutory deductions apply to one employee. The amounts come from the rules."""
    x.need("payPrep")
    e = x.need_scope(str(d.get("emp") or ""))
    v = dict(pf=bool(d.get("pf")), esic=bool(d.get("esic")), pt=bool(d.get("pt")), tds=int(number(d, "tds", 0, 10**7) or 0), by_id=x.id, at=clock.stamp())
    if x.c.execute(select(pay_profile.c.emp_id).where(pay_profile.c.emp_id == e["id"])).first():
        x.c.execute(update(pay_profile).where(pay_profile.c.emp_id == e["id"]).values(**v))
    else:
        x.c.execute(insert(pay_profile).values(emp_id=e["id"], **v))
    audit(x, "Changed payroll deductions", f"Employee {e['id']}", now=", ".join(k.upper() for k in ("pf", "esic", "pt", "tds") if v[k]) or "None", emp=e["id"])
    _refresh(x)
    return "Saved. Open payrolls are calculated again."


# ── the calculation ─────────────────────────────────────────────────────────
def _gross(rows: list, ym: str) -> float:
    """Monthly gross; a revision inside the month counts by calendar days."""
    days = list(clock.days(ym + "-01", clock.month_end(ym)))
    eff = sorted(rows)
    return sum(next((ctc for e, _, ctc in reversed(eff) if e <= d), eff[0][2]) for d in days) / len(days) / 12


def compute(x: Ctx, ym: str, only: str = "", final: bool = False) -> list:
    """One line per employee. Employees who leave in this month are paid through Full & Final (`final`)."""
    c, first, last, R = x.c, ym + "-01", clock.month_end(ym), Rules(x.c)
    salary, prof, adj, inc, out = {}, {}, {}, {}, []
    for r in c.execute(select(employee_salary.c.emp_id, employee_salary.c.eff, employee_salary.c.id, employee_salary.c.ctc)):
        salary.setdefault(r[0], []).append((r[1], r[2], r[3]))
    for r in c.execute(select(pay_profile)).mappings():
        prof[r["emp_id"]] = dict(r)
    has_pf = {e for e, p in c.execute(select(employee_sensitive.c.emp_id, employee_sensitive.c.pf_no)) if p}
    for r in c.execute(select(pay_adjust).where(pay_adjust.c.ym == ym)).mappings():
        adj.setdefault(r["emp_id"], []).append(dict(r))
    for r in c.execute(select(incentive).where(incentive.c.status == "Approved", incentive.c.paid == "", incentive.c.ym <= ym)).mappings():
        inc.setdefault(r["emp_id"], []).append(dict(r))
    lwp = {i for i, in c.execute(select(leave_app.c.id).where(leave_app.c.type == "LWP"))}
    att = month_rows(c, ym)
    for e in x.people.values():
        lwd = e["lwd"] if e["status"] in ("Notice Period", "Relieved") else ""
        if only and e["id"] != only or e["doj"] > last or lwd and lwd < first or lwd and lwd <= last and not final:
            continue
        o = dict(e=e["id"], dept=e["dept"], desig=e["desig"], hold="")
        if e["id"] not in salary:
            out.append(dict(o, gross=0, earned=0, net=0, hold="No salary is recorded"))
            continue
        v, gross = R.values(last, e), _gross(salary[e["id"]], ym)
        a, b = max(first, e["doj"]), min(last, lwd or last)
        here = sum(1 for _ in clock.days(a, b))
        whole = a == first and b == last
        outside = 0 if whole else v["payDays"] - min(v["payDays"], here)
        absent = half = unpaid = wait = 0
        for r in att.get(e["id"], []):
            if not a <= r["d"] <= b:
                continue
            hl = bool(r["leave_id"]) and r["st"] != "On Leave"           # a half-day leave: the other half was to be worked
            if r["leave_id"] in lwp:
                unpaid += .5 if hl else 1
            if r["st"] == "Absent":
                absent += 1
            elif r["st"] == "Half Day" and (not hl or r["in_m"] is None and r["out_m"] is None) or r["st"].startswith("Missing") and not hl:
                half += 1
            elif r["st"] == "Awaiting Data":
                wait += 1
        lop = min(v["payDays"], outside + absent + half * .5 + unpaid)
        paid = v["payDays"] - lop
        earned = round(gross * paid / v["payDays"])
        parts = split(earned, structure(c, e, last)["parts"])
        s = assess([r for r in att.get(e["id"], []) if r["d"] <= b], ym, lambda d, e=e: R.values(d, e), hourly_rate(c, e, ym, R))
        p = prof.get(e["id"]) or dict(pf=e["id"] in has_pf, esic=False, pt=True, tds=0)
        pf = min(round(parts[0][1] * v["pfPct"] / 100), round(v["pfCap"])) if p["pf"] else 0
        esic = math.ceil(earned * v["esicPct"] / 100) if p["esic"] and gross <= v["esicLimit"] else 0
        pt = round(v["ptFeb"] if ym.endswith("-02") else v["pt"]) if p["pt"] and earned else 0
        mine, extra = inc.get(e["id"], []), adj.get(e["id"], [])
        o.update(gross=round(gross), paid=paid, lop=lop, absent=absent, half=half, lwp=unpaid, outside=outside, wait=wait, earned=earned, parts=parts, pf=pf, esic=esic, pt=pt,
                 tds=p["tds"] if earned else 0, ded=round(s["hrAmt"] or 0), hrs=s["hrs"], fine=round(s["fine"]), nshort=s["count"], rate=round(gross / v["payDays"] / v["hoursPerDay"], 2),
                 inc=0 if final else sum(i["sys"] if i["adj"] is None else i["adj"] for i in mine), incs=[] if final else [i["id"] for i in mine],
                 reimb=sum(z["amount"] for z in extra if z["kind"] == "Reimbursement"), add=sum(z["amount"] for z in extra if ADJUST[z["kind"]] > 0 and z["kind"] != "Reimbursement"),
                 less=sum(z["amount"] for z in extra if ADJUST[z["kind"]] < 0), extra=[[z["kind"], z["amount"], z["note"]] for z in extra])
        o["net"] = earned + o["inc"] + o["reimb"] + o["add"] - pf - esic - pt - o["tds"] - o["ded"] - o["fine"] - o["less"]
        if o["net"] < 0:
            o["hold"] = "The deductions are higher than the salary"
        out.append(o)
    return out


def _write(x: Ctx, ym: str) -> list:
    rows = compute(x, ym)
    x.c.execute(delete(payroll_line).where(payroll_line.c.ym == ym))
    if rows:
        x.c.execute(insert(payroll_line), [dict(ym=ym, emp_id=r["e"], net=r["net"], data=json.dumps(r), hold=r["hold"]) for r in rows])
    x.c.execute(update(payroll_run).where(payroll_run.c.ym == ym).values(calc_at=clock.stamp()))
    return rows


def _refresh(x: Ctx) -> None:
    for ym, in x.c.execute(select(payroll_run.c.ym).where(payroll_run.c.stage <= 4)).all():
        _write(x, ym)


def own_month(x: Ctx, ym: str):
    """29-Dec-2026: the attendance deductions of the signed-in person for one month, exactly as payroll has them, so an
    employee sees them from the first day of the month and not only on the salary slip. The figures are `compute` for
    this one person (or, once the month is locked, the stored payroll line); nothing is calculated a second way. The
    date lines repeat the day rules of `compute` only to say which date each unpaid day belongs to; when they do not
    add up to the payroll figure (`ok` false) the page shows the totals without dates. Own record only: there is no
    way to ask for another person."""
    c, me, first, last = x.c, x.id, ym + "-01", clock.month_end(ym)
    e = x.people.get(me)
    if not e or e["doj"] > last:
        return None
    stage = c.execute(select(payroll_run.c.stage).where(payroll_run.c.ym == ym)).scalar()
    z = None
    if stage is not None and stage >= 7:                                # locked: the stored line is the payroll
        z = next((json.loads(t) for t, in c.execute(select(payroll_line.c.data).where(payroll_line.c.ym == ym, payroll_line.c.emp_id == me))), None)
    final = z is not None
    if z is None:
        rows = compute(x, ym, only=me) or compute(x, ym, only=me, final=True)      # a leaver's month is calculated through Full & Final
        z = rows[0] if rows else None
    if z is None:
        return None
    R = Rules(c)
    v = R.values(last, e)
    lwd = e["lwd"] if e["status"] in ("Notice Period", "Relieved") else ""
    a, b = max(first, e["doj"]), min(last, lwd or last)
    paid = bool(z.get("gross"))
    day = z["gross"] / v["payDays"] if paid else None
    lwp = {i for i, in c.execute(select(leave_app.c.id).where(leave_app.c.type == "LWP", leave_app.c.emp_id == me))}
    wait = {r for r, in c.execute(select(regularization.c.d).where(regularization.c.emp_id == me, regularization.c.status == "Pending", regularization.c.d >= first, regularization.c.d <= last))}
    asked = [(p, q) for p, q in c.execute(select(leave_app.c.d1, leave_app.c.d2).where(leave_app.c.emp_id == me, leave_app.c.status == "Pending", leave_app.c.d1 <= last, leave_app.c.d2 >= first))]
    pend = lambda dt: dt in wait or any(p <= dt <= q for p, q in asked)  # noqa: E731
    att = month_rows(c, ym, me).get(me, [])
    out, days = [], 0.0
    def add(dt, cat, n, why):
        nonlocal days
        days += n
        out.append(dict(d=dt, cat=cat, days=n, amt=round(day * n, 2) if paid else None, why=why, pend=pend(dt) if dt else False))
    if z.get("outside") or (not paid and (a != first or b != last)):
        n = z["outside"] if paid else v["payDays"] - min(v["payDays"], sum(1 for _ in clock.days(a, b)))
        if n:
            add("", "Outside Employment", n, "Days of the month before the joining date or after the last working date.")
    for r in att:
        if not a <= r["d"] <= b:
            continue
        hl = bool(r["leave_id"]) and r["st"] != "On Leave"
        if r["leave_id"] in lwp:
            add(r["d"], "Leave Without Pay", .5 if hl else 1, "Approved Leave Without Pay.")
        if r["st"] == "Absent":
            add(r["d"], "Absent", 1, "No punches and no approved leave for this date.")
        elif r["st"] == "Half Day" and (not hl or r["in_m"] is None and r["out_m"] is None):
            add(r["d"], "Half Day", .5, "Counted as a half day.")
        elif r["st"].startswith("Missing") and not hl:
            add(r["d"], r["st"], .5, "Treated as a half day until a regularization request is approved.")
    sh = assess([r for r in att if r["d"] <= b], ym, lambda dt: R.values(dt, e), hourly_rate(c, e, ym, R) if paid else None)
    for r in sh["rows"]:
        out.append(dict(d=r["d"], cat={"Hourly": "Hourly Deduction", "Fine": "Shortfall Fine"}.get(r["kind"], "Waived"), short=r["short"], hrs=r["hrs"],
                        amt=(r["amt"] if r["kind"] != "Waived" else 0) if paid or r["kind"] != "Hourly" else None, why=r["why"], pend=pend(r["d"])))
    out.sort(key=lambda r: r["d"])
    if not paid:                                                        # no salary on record: days and hours, never an amount
        return dict(m=ym, final=False, paid=False, unpaid=min(v["payDays"], days), hrs=sh["hrs"], nfine=sum(1 for r in sh["rows"] if r["kind"] == "Fine"),
                    payDays=v["payDays"], hpd=v["hoursPerDay"], lines=out, ok=True)
    ok = abs(min(v["payDays"], days) - z["lop"]) < .01 and round(sh["hrAmt"] or 0) == z["ded"] and round(sh["fine"]) == z["fine"]
    lost = z["gross"] - z["earned"]
    return dict(m=ym, final=final, paid=True, gross=z["gross"], day=round(day, 2), rate=z["rate"], payDays=v["payDays"], hpd=v["hoursPerDay"], unpaid=z["lop"], unpaidAmt=lost,
                hrs=z["hrs"], ded=z["ded"], fine=z["fine"], nfine=sum(1 for r in sh["rows"] if r["kind"] == "Fine"), total=lost + z["ded"] + z["fine"], wait=z.get("wait", 0),
                lines=out if ok else [], ok=ok)


def lines(c, ym: str) -> list:
    return [json.loads(d) for d, in c.execute(select(payroll_line.c.data).where(payroll_line.c.ym == ym).order_by(payroll_line.c.emp_id))]


def open_run(c, ym: str) -> bool:
    """Payroll is in use and this month is not locked."""
    s = c.execute(select(payroll_run.c.stage).where(payroll_run.c.ym == ym)).scalar()
    return s < 7 if s is not None else bool(c.execute(select(payroll_run.c.ym)).first())


def open_incentives(c, emp: str) -> list:
    return [dict(r) for r in c.execute(select(incentive).where(incentive.c.emp_id == emp, incentive.c.status == "Approved", incentive.c.paid == "")).mappings()]


def mark_paid(c, ids: list, where: str) -> None:
    if ids:
        c.execute(update(incentive).where(incentive.c.id.in_(ids)).values(paid=where))


# ── the steps of a month ────────────────────────────────────────────────────
def _run(x: Ctx, ym) -> dict:
    r = x.c.execute(select(payroll_run).where(payroll_run.c.ym == str(ym))).mappings().first()
    if not r:
        raise Refuse("This payroll has not been started.")
    return dict(r)


def pay_start(x: Ctx, d: dict):
    x.need("payPrep")
    ym = str(d.get("ym") or "")
    date({"ym": ym + "-01"}, "ym", "the month")
    if ym >= clock.today()[:7]:
        raise Refuse("The payroll of a month starts after the month has ended.", "ym")
    if x.c.execute(select(payroll_run.c.ym).where(payroll_run.c.ym == ym)).first():
        raise Refuse("This payroll is already started.", "ym")
    x.c.execute(insert(payroll_run).values(ym=ym, stage=0, ver=1, by_id=x.id))
    rows = _write(x, ym)
    if not rows:
        raise Refuse("Nobody was employed in this month.", "ym")
    audit(x, "Started payroll", f"Payroll {ym}", now=f"{len(rows)} employee(s)")
    return f"Payroll {documents.month_name(ym)} started with {len(rows)} employee(s)."


def blockers(c, ym: str, stage: int) -> list:
    a, b, out = ym + "-01", clock.month_end(ym), []
    if stage == 0:
        n = len(c.execute(select(regularization.c.id).where(regularization.c.status == "Pending", regularization.c.d >= a, regularization.c.d <= b)).all())
        w = sum(r.get("wait", 0) for r in lines(c, ym))
        out += [f"{n} regularization request(s) of this month are pending"] if n else []
        out += [f"{w:g} day(s) still wait for attendance data"] if w else []
        from .attendance import Shifts
        from .roster import missing
        from .schema import employee
        S, people, n = Shifts(c), {r["id"]: dict(r) for r in c.execute(select(employee)).mappings()}, 0
        ws = clock.add_days(a, -clock.weekday(a))
        while ws <= min(b, clock.today()):
            n += sum(len(v) for v in missing(c, S, people, ws, approved=True).values())
            ws = clock.add_days(ws, 7)
        out += [f"{n} week(s) of employees on a flexible schedule have no approved roster, so their usual shift and weekly off were used"] if n else []
    if stage == 1:
        n = len(c.execute(select(leave_app.c.id).where(leave_app.c.status.in_(("Pending", "Cancellation Requested")), leave_app.c.d1 <= b, leave_app.c.d2 >= a)).all())
        out += [f"{n} leave application(s) of this month are pending"] if n else []
    if stage == 3:
        n = len(c.execute(select(incentive.c.id).where(incentive.c.ym <= ym, incentive.c.status.in_(("Calculated", "Pending Approval")))).all())
        out += [f"{n} incentive(s) up to this month are not approved yet and would be paid later"] if n else []
    if stage == 4:
        held = [r["e"] for r in lines(c, ym) if r["hold"]]
        out += [f"{len(held)} employee(s) are on hold: {', '.join(held[:3])}"] if held else []
    return out


def pay_step(x: Ctx, d: dict):
    r = _run(x, d.get("ym"))
    ym, st, name = r["ym"], r["stage"], documents.month_name(r["ym"])
    x.need("payRun" if st in (4, 6, 8) else "payPrep")
    if st == 5 or st > 8 or d.get("from") != st:
        raise Refuse("The payroll is not at this step any more." if st != 5 else "The payroll is waiting for management approval.")
    stop = blockers(x.c, ym, st)
    why = txt(d, "reason", "a reason to continue", 5 if stop else 0, 500) if stop else ""
    if st <= 4:
        _write(x, ym)
    v: dict = dict(stage=st + 1)
    if st == 4:
        s = flow.start(x, "payroll", ym, f"Payroll {name} · version {r['ver']}")
        msg = f"Payroll {name} submitted to {x.name(s['approver'])}."
    elif st == 6:
        rows = lines(x.c, ym)
        for z in rows:
            mark_paid(x.c, z.get("incs", []), ym)
        v["locked_at"] = clock.stamp()
        msg = f"Payroll {name} is locked. Pay the salaries in your bank; HRIntel does not move money."
    elif st == 7:
        n = 0
        for z in lines(x.c, ym):
            if z["hold"]:
                continue
            documents.finished(x, z["e"], "Salary Slip", f"Salary Slip {name}", ym, slip(x, z, ym), "Generated")
            if z["inc"]:
                documents.finished(x, z["e"], "Incentive Statement", f"Incentive Statement {name}", ym, inc_body(x, z, ym), "Generated")
            if z["reimb"]:
                documents.finished(x, z["e"], "Reimbursement Statement", f"Reimbursement Statement {name}", ym, reimb_body(x, z, ym), "Generated")
            n += 1
        msg = f"{n} salary slip(s) generated. They are visible to the employees after publication."
    elif st == 8:
        kinds = ("Salary Slip", "Incentive Statement", "Reimbursement Statement")
        x.c.execute(update(document).where(document.c.period == ym, document.c.type.in_(kinds), document.c.status == "Generated").values(status="Published", pub_on=clock.today()))
        v["published_at"] = clock.stamp()
        msg = f"Salary slips of {name} published."
    else:
        msg = f"{STAGES[st]} completed for {name}."
    x.c.execute(update(payroll_run).where(payroll_run.c.ym == ym).values(**v))
    audit(x, "Payroll step completed", f"Payroll {ym}", STAGES[st], why or (STAGES[st + 1] if st < 8 else "Published"))
    return msg


def _pay_hook(x, rec, event, step, d):
    if event == "step":
        return None
    x.c.execute(update(payroll_run).where(payroll_run.c.ym == rec).values(stage=6 if event == "approved" else 4, note=step["note"]))
    return "Payroll approved. The Finance Head locks it." if event == "approved" else "Payroll returned to Finance Review."


def pay_reopen(x: Ctx, d: dict):
    x.need("payReopen")
    r, why = _run(x, d.get("ym")), txt(d, "reason", "a reason", 5, 500)
    if r["stage"] < 7:
        raise Refuse("Only a locked payroll can be reopened.")
    ym = r["ym"]
    for z in x.c.execute(select(payroll_line).where(payroll_line.c.ym == ym)).mappings().all():
        x.c.execute(insert(payroll_archive).values(ym=ym, ver=r["ver"], emp_id=z["emp_id"], net=z["net"], data=z["data"], hold=z["hold"], at=clock.stamp()))
    x.c.execute(update(incentive).where(incentive.c.paid == ym).values(paid=""))
    x.c.execute(update(payroll_run).where(payroll_run.c.ym == ym).values(stage=4, ver=r["ver"] + 1, locked_at="", published_at="", note=why))
    _write(x, ym)
    audit(x, "Reopened payroll", f"Payroll {ym}", f"Locked · version {r['ver']}", why)
    return f"Payroll {documents.month_name(ym)} is back in Finance Review as version {r['ver'] + 1}. Version {r['ver']} is kept."


def pay_calc(x: Ctx, d: dict):
    x.need("payPrep")
    r = _run(x, d.get("ym"))
    if r["stage"] > 4:
        raise Refuse("This payroll is already submitted.")
    _write(x, r["ym"])
    audit(x, "Recalculated", f"Payroll {r['ym']}")
    return "Payroll calculated again from the current records."


def pay_adjust_add(x: Ctx, d: dict):
    x.need("payPrep")
    r, e = _run(x, d.get("ym")), x.need_scope(str(d.get("emp") or ""))
    if r["stage"] > 4:
        raise Refuse("This payroll is already submitted.")
    if e["id"] == x.id:
        raise Refuse("Another person must record an amount for your own salary.")
    if d.get("kind") not in ADJUST:
        raise Refuse("Select the type.", "kind")
    n = number(d, "amount", 1, 10**7)
    if n is None:
        raise Refuse("Enter the amount.", "amount")
    why = txt(d, "note", "the reason", 5, 300)
    x.c.execute(insert(pay_adjust).values(ym=r["ym"], emp_id=e["id"], kind=d["kind"], amount=round(n), note=why, by_id=x.id, at=clock.stamp()))
    _write(x, r["ym"])
    audit(x, "Added payroll entry", f"Payroll {r['ym']} · {e['id']}", now=f"{d['kind']} · {why}", emp=e["id"])
    return f"{d['kind']} added."


def pay_adjust_del(x: Ctx, d: dict):
    x.need("payPrep")
    a = one(x.c, pay_adjust, d.get("id"))
    if _run(x, a["ym"])["stage"] > 4:
        raise Refuse("This payroll is already submitted.")
    x.c.execute(delete(pay_adjust).where(pay_adjust.c.id == a["id"]))
    _write(x, a["ym"])
    audit(x, "Removed payroll entry", f"Payroll {a['ym']} · {a['emp_id']}", f"{a['kind']} · {a['note']}", emp=a["emp_id"])
    return "Entry removed."


def pay_compare_load(x: Ctx, d: dict):
    """Parallel run: the net amounts of the existing salary sheet beside the ones of HRIntel."""
    x.need("payPrep")
    ym, rows, n = _run(x, d.get("ym"))["ym"], employee_import.read(d, COPY, ("Employee ID", "Net Payable")), 0
    x.c.execute(delete(pay_compare).where(pay_compare.c.ym == ym))
    for r in rows:
        if r.get("emp") not in x.people:
            raise Refuse(f"Row {r['_row']}: the Employee ID '{r.get('emp', '')}' does not exist.")
        net = number(r, "net", 0, 10**8)
        if net is None:
            raise Refuse(f"Row {r['_row']}: the net payable is missing.")
        if x.c.execute(select(pay_compare.c.id).where(pay_compare.c.ym == ym, pay_compare.c.emp_id == r["emp"])).first():
            raise Refuse(f"Row {r['_row']}: {r['emp']} is in the sheet twice.")
        x.c.execute(insert(pay_compare).values(ym=ym, emp_id=r["emp"], net=round(net), note=str(r.get("note") or "")[:300], by_id=x.id, at=clock.stamp()))
        n += 1
    audit(x, "Loaded salary sheet", f"Payroll {ym}", now=f"{n} row(s) for comparison")
    return f"{n} row(s) loaded for the comparison."


def filed(x: Ctx, d: dict):
    """Ticks a statutory due date after it was done outside HRIntel."""
    x.need("payPrep")
    ym, _, kind = str(d.get("k") or "").partition(":")
    if kind not in [f[0] for f in FILINGS]:
        raise Refuse("Unknown item.")
    _run(x, ym)
    x.c.execute(delete(compliance).where(compliance.c.k == d["k"]))
    if d.get("ok"):
        x.c.execute(insert(compliance).values(k=d["k"], by_id=x.id, at=clock.stamp(), note=txt(d, "reason", "the challan or reference number", 3, 300)))
    audit(x, "Statutory checklist", d["k"], now="Done" if d.get("ok") else "Reopened")
    return "Saved."


# ── documents ───────────────────────────────────────────────────────────────
def _who(x, z, ym) -> dict:
    e = x.people[z["e"]]
    acc = x.c.execute(select(employee_sensitive.c.bank_account).where(employee_sensitive.c.emp_id == e["id"])).scalar()
    acc = x.keys.decrypt(acc) if acc and x.keys else ""
    return {"k": "t", "w": [1.2, 2, 1.2, 1.6], "rows": [["Employee Name", e["name"], "Employee ID", e["id"]], ["Designation", z.get("desig") or e["desig"], "Department", z["dept"]],
                                                       ["Salary Month", documents.month_name(ym), "Paid Days", f"{z.get('paid', 0):g}"],
                                                       ["Bank Account", "X" * 6 + acc[-4:] if len(acc) > 4 else "Not recorded", "Joining Date", documents.nice(e["doj"])]]}


def slip(x, z: dict, ym: str) -> list:
    earn = z["parts"] + [["Incentive", z["inc"]]] * bool(z["inc"]) + [[k, a] for k, a, _ in z["extra"] if ADJUST[k] > 0]
    less = [["Provident Fund", z["pf"]], ["ESIC", z["esic"]], ["Professional Tax", z["pt"]], ["Tax Deducted At Source", z["tds"]],
            [f"Hourly Shortfall Deduction ({z['hrs']} h)", z["ded"]], ["Shortfall Fine", z["fine"]]] + [[k, a] for k, a, _ in z["extra"] if ADJUST[k] < 0]
    less = [q for q in less if q[1]]
    rows = []
    for i in range(max(len(earn), len(less))):
        a, b = earn[i] if i < len(earn) else ["", None], less[i] if i < len(less) else ["", None]
        rows.append([a[0], letters.rupees(a[1]) if a[0] else "", b[0], letters.rupees(b[1]) if b[0] else ""])
    rows.append(["Total Earnings", letters.rupees(sum(q[1] for q in earn)), "Total Deductions", letters.rupees(sum(q[1] for q in less))])
    return [{"k": "h", "t": f"Salary Slip for {documents.month_name(ym)}"}, _who(x, z, ym), {"k": "t", "head": ["Earnings", "Amount", "Deductions", "Amount"], "num": [1, 3], "w": [2, 1, 2, 1], "rows": rows},
            {"k": "h", "t": f"Net Payable Salary: {letters.rupees(z['net'])}"}, {"k": "p", "t": "This is a computer-generated salary slip and does not need a signature."}]


def inc_body(x, z: dict, ym: str) -> list:
    rows = [[i["id"], documents.month_name(i["ym"]), i["basis"] or "—", letters.rupees(i["sys"] if i["adj"] is None else i["adj"])]
            for i in x.c.execute(select(incentive).where(incentive.c.id.in_(z["incs"]))).mappings()]
    return [{"k": "h", "t": f"Incentive Statement for {documents.month_name(ym)}"}, _who(x, z, ym),
            {"k": "t", "head": ["Incentive", "Period", "Basis", "Amount"], "num": [3], "w": [1, 1, 3, 1], "rows": rows + [["Total", "", "", letters.rupees(z["inc"])]]}]


def reimb_body(x, z: dict, ym: str) -> list:
    return [{"k": "h", "t": f"Reimbursement Statement for {documents.month_name(ym)}"}, _who(x, z, ym),
            {"k": "t", "head": ["Reimbursement", "Amount"], "num": [1], "w": [3, 1], "rows": [[n, letters.rupees(a)] for k, a, n in z["extra"] if k == "Reimbursement"] + [["Total", letters.rupees(z["reimb"])]]}]


def fy_of(ym: str) -> str:
    y = int(ym[:4]) - (ym[5:] < "04")
    return f"FY {y}-{(y + 1) % 100:02d}"


def annual(x: Ctx, d: dict):
    """The Annual Salary Statement of a financial year, from the locked payrolls."""
    x.need("payRun")
    fy, by, n = str(d.get("fy") or ""), {}, 0
    for ym, in x.c.execute(select(payroll_run.c.ym).where(payroll_run.c.stage >= 7).order_by(payroll_run.c.ym)).all():
        if fy_of(ym) == fy:
            for z in lines(x.c, ym):
                if not z["hold"]:
                    by.setdefault(z["e"], []).append((ym, z))
    if not by:
        raise Refuse("There is no locked payroll in this financial year.")
    for eid, rows in by.items():
        t = [[documents.month_name(m)] + [letters.rupees(v) for v in _sums(z)] for m, z in rows]
        tot = [sum(q) for q in zip(*[_sums(z) for _, z in rows])]
        e = x.people[eid]
        body = [{"k": "h", "t": f"Annual Salary Statement {fy}"}, {"k": "t", "rows": [["Employee", f"{e['name']} ({eid})", "Department", e["dept"]]]},
                {"k": "t", "head": ["Month", "Earned Gross", "Incentive And Other", "PF, ESIC, PT, TDS", "Other Deductions", "Net Payable"], "num": [1, 2, 3, 4, 5],
                 "rows": t + [["Total"] + [letters.rupees(v) for v in tot]]}, {"k": "p", "t": "This statement is not Form 16. Form 16 is issued from the statutory system."}]
        documents.finished(x, eid, "Annual Salary Statement", f"Annual Salary Statement {fy}", fy, body, "Published")
        n += 1
    audit(x, "Generated annual statements", fy, now=f"{n} employee(s)")
    return f"{n} Annual Salary Statement(s) for {fy} published."


def _sums(z: dict) -> list:
    return [z["earned"], z["inc"] + z["add"] + z["reimb"], z["pf"] + z["esic"] + z["pt"] + z["tds"], z["ded"] + z["fine"] + z["less"], z["net"]]


# ── incentives ──────────────────────────────────────────────────────────────
def _rate(slabs: list, pct: float):
    hit = [r for at, r in slabs if pct >= at]
    return hit[-1] if hit else 0


def inc_amount(x: Ctx, rl: dict, e: dict, target, actual: float, on: str) -> tuple:
    """The rule engine: (amount, how it was reached)."""
    slabs, unit = json.loads(rl["slabs"]), rl["unit"] or "units"
    pct = actual / target * 100 if target else 100
    least = Rules(x.c).approved("incMin", on, e)
    how = f"Achieved {actual:g} {unit}" + (f" of {target:g} ({pct:.0f}%)" if target else "")
    if target and least is not None and pct < least:
        return 0, f"{how}; below the minimum achievement of {least:g}%"
    rate = _rate(slabs, pct)
    amt = {"percent": actual * rate / 100, "unit": actual * rate, "fixed": rate}[rl["mode"]]
    how += {"percent": f" × {rate:g}%", "unit": f" × ₹{rate:g}", "fixed": f": slab amount ₹{rate:g}"}[rl["mode"]]
    if rl["cap"] and amt > rl["cap"]:
        amt, how = rl["cap"], how + f"; limited to ₹{rl['cap']}"
    return round(amt), how


def rule_save(x: Ctx, d: dict):
    x.need("rulePay")
    if d.get("mode") not in MODES:
        raise Refuse("Select the calculation.", "mode")
    slabs = sorted([number({"slabs": a}, "slabs", 0, 1000) or 0, number({"slabs": r}, "slabs", 0, 10**7) or 0] for a, r in d.get("slabs") or [] if str(r).strip())
    if not slabs or len({s[0] for s in slabs}) != len(slabs):
        raise Refuse("Enter at least one slab, each starting percentage once.", "slabs")
    scope, cap = d.get("scope") or "Organization", number(d, "cap", 0, 10**7)
    target = _target(x, scope, str(d.get("target") or ""), "scope")
    rid = next_id(x.c, incentive_rule, "IR")
    x.c.execute(insert(incentive_rule).values(id=rid, name=txt(d, "name", "the rule name", 3), scope=scope, target=target, mode=d["mode"], unit=txt(d, "unit", "the unit", 1, 60),
                                              slabs=json.dumps(slabs), cap=round(cap) if cap else None, status="Pending Approval", by_id=x.id, at=clock.stamp(),
                                              reason=txt(d, "reason", "the reason", 5, 500)))
    s = flow.start(x, "incrule", rid, f"{rid} · {d['name']}")
    audit(x, "Proposed incentive rule", rid, now=str(d["name"]))
    return f"Incentive rule {rid} sent to {x.name(s['approver'])} for approval."


def _rule_hook(x, rec, event, step, d):
    if event != "step":
        x.c.execute(update(incentive_rule).where(incentive_rule.c.id == rec).values(status="Active" if event == "approved" else "Rejected", appr_id=x.id))


def rule_off(x: Ctx, d: dict):
    x.need("rulePay")
    r = one(x.c, incentive_rule, d.get("id"))
    if r["status"] not in ("Active", "Draft"):
        raise Refuse("This rule is not in use.")
    x.c.execute(update(incentive_rule).where(incentive_rule.c.id == r["id"]).values(status="Retired"))
    audit(x, "Retired incentive rule", r["id"], r["status"], txt(d, "reason", "a reason", 1, 300))
    return "Rule retired. Incentives already calculated stay."


def _inc_add(x: Ctx, d: dict) -> str:
    e, rl = x.need_scope(str(d.get("emp") or "")), one(x.c, incentive_rule, d.get("rule"))
    ym = str(d.get("ym") or "")[:7]
    date({"ym": ym + "-01"}, "ym", "the month")
    if e["id"] == x.id:
        raise Refuse("Another person must record your own incentive.", "emp")
    if rl["status"] not in ("Active", "Draft") or not applies(rl["scope"], rl["target"], e):
        raise Refuse("This rule does not apply to the employee.", "rule")
    if ym > clock.today()[:7]:
        raise Refuse("The month is in the future.", "ym")
    if x.c.execute(select(incentive.c.id).where(incentive.c.emp_id == e["id"], incentive.c.ym == ym, incentive.c.rule == rl["id"], incentive.c.status != "Rejected")).first():
        raise Refuse(f"{e['name']} already has an incentive of this rule for this month.", "emp")
    target, actual = number(d, "target", 0, 10**10), number(d, "actual", 0, 10**10)
    if actual is None:
        raise Refuse("Enter the achieved value.", "actual")
    amt, how = inc_amount(x, rl, e, target, actual, ym + "-01")
    src, iid = txt(d, "basis", most=200), next_id(x.c, incentive, "INC")
    x.c.execute(insert(incentive).values(id=iid, emp_id=e["id"], ym=ym, rule=rl["id"], target=target, actual=actual, basis=how + (f". Source: {src}" if src else ""), sys=amt,
                                         status="Calculated", on=clock.today(), by_id=x.id))
    audit(x, "Calculated incentive", iid, now=e["name"] + " (amount restricted)", emp=e["id"])
    return iid


def inc_save(x: Ctx, d: dict):
    x.need("payPrep")
    iid = _inc_add(x, d)
    return dict(message=f"Incentive {iid} calculated.", id=iid)


def inc_import(x: Ctx, d: dict):
    x.need("payPrep")
    rows = employee_import.read(d, INPUT, ("Employee ID", "Month", "Rule ID", "Actual"))
    for r in rows:
        try:
            _inc_add(x, r)
        except Refuse as e:
            raise Refuse(f"Row {r['_row']}: {e} Nothing was imported.") from None
    return f"{len(rows)} incentive(s) calculated."


def inc_submit(x: Ctx, d: dict):
    x.need("payPrep")
    ids, n = [d["id"]] if d.get("id") else [i for i, in x.c.execute(select(incentive.c.id).where(incentive.c.status == "Calculated", incentive.c.by_id != "")).all()], 0
    for i in ids:
        r = one(x.c, incentive, i)
        if r["status"] != "Calculated":
            raise Refuse(f"{i} is already submitted.")
        x.c.execute(update(incentive).where(incentive.c.id == i).values(status="Pending Approval"))
        flow.start(x, "incentive", i, f"{i} · {x.name(r['emp_id'])} · {documents.month_name(r['ym'])}", r["emp_id"])
        audit(x, "Submitted incentive", i, "Calculated", "Pending Approval", r["emp_id"])
        n += 1
    if not n:
        raise Refuse("There is nothing to submit.")
    return f"{n} incentive(s) sent for approval."


def inc_adjust(x: Ctx, d: dict):
    """The system value is never overwritten; the adjustment stands beside it."""
    x.need("incAdjust")
    r, n = one(x.c, incentive, d.get("id")), number(d, "amount", 0, 10**7)
    if r["paid"] or r["status"] not in ("Pending Approval", "Approved", "Calculated") or r["emp_id"] == x.id:
        raise Refuse("This incentive can no longer be adjusted.")
    if n is None:
        raise Refuse("Enter the adjusted amount.", "amount")
    why = txt(d, "reason", "a reason", 10, 500)
    x.c.execute(update(incentive).where(incentive.c.id == r["id"]).values(adj=round(n), adj_reason=why, adj_by=x.id, adj_on=clock.today()))
    _refresh(x)
    audit(x, "Adjusted incentive", f"{r['id']} · {x.name(r['emp_id'])}", f"System {letters.rupees(r['sys'])}", f"Adjusted {letters.rupees(n)} · system value kept", r["emp_id"])
    return "Adjustment saved. The system-calculated value is unchanged."


def _inc_hook(x, rec, event, step, d):
    if event != "step":
        x.c.execute(update(incentive).where(incentive.c.id == rec).values(status="Approved" if event == "approved" else "Rejected"))
        _refresh(x)
        return "Incentive approved. It is paid with the next payroll." if event == "approved" else "Incentive rejected."


# ── what one person sees ────────────────────────────────────────────────────
def snap(x: Ctx, steps) -> dict:
    c, see = x.c, x.can["pay"] or x.can["payPrep"]
    strs = [dict(id=r["id"], name=r["name"], scope=r["scope"], target=x.name(r["target"]) if r["scope"] == "Employee" else r["target"], eff=r["eff"], parts=json.loads(r["parts"]),
                 status=r["status"], by=x.name(r["by_id"]) if r["by_id"] else "HRIntel", reason=r["reason"], **steps.of("structure", r["id"]))
            for r in c.execute(select(salary_structure).order_by(salary_structure.c.id)).mappings()]
    out: dict = dict(payStages=STAGES, structs=strs if see or "S" in x.letters else [],
                     myStruct={e: structure(c, x.people[e], clock.today())["parts"] for e in x.scope if see or e == x.id})
    keep = lambda e: see or e == x.id  # noqa: E731
    out["inc"] = [dict({k: r[k] for k in ("id", "ym", "rule", "target", "actual", "basis", "sys", "adj", "adj_reason", "adj_on", "status", "on", "paid")}, e=r["emp_id"],
                       adj_by=x.name(r["adj_by"]) if r["adj_by"] else "", **steps.of("incentive", r["id"]))
                  for r in c.execute(select(incentive).order_by(incentive.c.id.desc())).mappings() if keep(r["emp_id"]) and (see or r["status"] == "Approved")]
    out["incRules"] = [dict(id=r["id"], name=r["name"], scope=r["scope"], target=x.name(r["target"]) if r["scope"] == "Employee" else r["target"], tgt=r["target"], mode=r["mode"], unit=r["unit"],
                            slabs=json.loads(r["slabs"]), cap=r["cap"], status=r["status"], reason=r["reason"], **steps.of("incrule", r["id"]))
                       for r in c.execute(select(incentive_rule).order_by(incentive_rule.c.id)).mappings()] if see else [dict(id=i, name=n) for i, n in c.execute(select(incentive_rule.c.id, incentive_rule.c.name))]
    if see:
        done = {r["k"]: dict(by=x.name(r["by_id"]), at=r["at"][:10], note=r["note"]) for r in c.execute(select(compliance)).mappings()}
        runs = []
        for r in c.execute(select(payroll_run).order_by(payroll_run.c.ym.desc()).limit(13)).mappings():
            nxt = clock.add_months(r["ym"] + "-01", 1)[:7]
            runs.append(dict(ym=r["ym"], stage=r["stage"], ver=r["ver"], calc=r["calc_at"], locked=r["locked_at"], published=r["published_at"], note=r["note"], rows=lines(c, r["ym"]),
                             stop=blockers(c, r["ym"], r["stage"]), adjust=[dict(id=a["id"], e=a["emp_id"], kind=a["kind"], amount=a["amount"], note=a["note"])
                                                                            for a in c.execute(select(pay_adjust).where(pay_adjust.c.ym == r["ym"])).mappings()],
                             cmp={a["emp_id"]: [a["net"], a["note"]] for a in c.execute(select(pay_compare).where(pay_compare.c.ym == r["ym"])).mappings()},
                             old=[[v, sum(n for n, in c.execute(select(payroll_archive.c.net).where(payroll_archive.c.ym == r["ym"], payroll_archive.c.ver == v)))]
                                  for v in range(1, r["ver"])],
                             file=[dict(k=f"{r['ym']}:{k}", name=n, due=f"{nxt}-{day:02d}" if day else clock.month_end(nxt), done=done.get(f"{r['ym']}:{k}")) for k, n, day in FILINGS],
                             **steps.of("payroll", r["ym"])))
        have, prof = {r["ym"] for r in runs}, {p["emp_id"]: p for p in c.execute(select(pay_profile)).mappings()}
        has_pf = {e for e, p in c.execute(select(employee_sensitive.c.emp_id, employee_sensitive.c.pf_no)) if p}
        out.update(pay=runs, payNext=[m for m in (clock.add_months(clock.today()[:7] + "-01", -i)[:7] for i in (1, 2, 3)) if m not in have], adjKinds=ADJUST, incModes=MODES,
                   prof={e: dict(pf=bool(p["pf"]), esic=bool(p["esic"]), pt=bool(p["pt"]), tds=p["tds"]) if (p := prof.get(e)) else dict(pf=e in has_pf, esic=False, pt=True, tds=0) for e in x.people})
    return out


def tasks(x: Ctx, s: dict, add) -> None:
    today = clock.today()
    for r in s.get("pay", []):
        due = clock.add_months(r["ym"] + "-01", 1)[:7] + "-05"
        st = r["stage"]
        if st in (4, 6, 8) and x.can["payRun"] or st in (0, 1, 2, 3, 7) and x.can["payPrep"]:
            add("T-PAY" + r["ym"], "action", "Payroll", f"{documents.month_name(r['ym'])} · {STAGES[st]}", clock.add_months(r["ym"] + "-01", 1), due, "pay-run", {"m": r["ym"]})
        if x.can["payPrep"] and st >= 7:
            for f in r["file"]:
                if not f["done"] and f["due"] <= clock.add_days(today, 7) and f["due"] >= clock.add_days(today, -40):
                    add("T-" + f["k"], "action", "Statutory Due Date", f"{f['name']} · {documents.month_name(r['ym'])}", clock.add_days(f["due"], -7), f["due"], "pay-tax", {"tab": "due"})
    if x.can["payPrep"] and s.get("payNext") and s["payNext"][0] == clock.add_months(today[:7] + "-01", -1)[:7]:
        add("T-PAYNEW", "action", "Payroll", f"{documents.month_name(s['payNext'][0])} · start the payroll", today[:7] + "-01", today[:7] + "-05", "pay-run", {})


flow.HOOK.update(structure=_str_hook, payroll=_pay_hook, incentive=_inc_hook, incrule=_rule_hook)
ACTIONS = {"str.propose": str_propose, "pay.profile": profile_save, "pay.start": pay_start, "pay.step": pay_step, "pay.reopen": pay_reopen, "pay.calc": pay_calc, "pay.adjust": pay_adjust_add,
           "pay.unadjust": pay_adjust_del, "pay.compare": pay_compare_load, "pay.filed": filed, "pay.annual": annual, "inc.rule": rule_save, "inc.ruleoff": rule_off, "inc.save": inc_save,
           "inc.import": inc_import, "inc.submit": inc_submit, "inc.adjust": inc_adjust}
