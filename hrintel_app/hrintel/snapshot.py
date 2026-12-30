"""Everything the screens of one person need, filtered for that person. What is not in here was never sent."""
from __future__ import annotations

from sqlalchemy import func, select

from . import clock, compoff, modules, onboarding
from .access import CAPS, ROLES, Ctx
from .attendance import Shifts, coverage, get_setting, unmapped
from .rules import Rules, text_of
from .schema import (app_user, attendance_day, audit_log, employee_history, employee_salary, holiday, holiday_cal,
                     comp_off, leave_app, leave_type, notification, policy_ack, probation_review, raw_punch, regularization, rule, rule_version,
                     shift, shift_alloc, sync_run)
from .service import balances, month

MONTHS = 2                                  # months sent at once; older ones are fetched when opened
OPEN = ("Pending", "Cancellation Requested")
LOGIN_ACTS = ("Created login", "Changed login", "Signed in", "Set password",
              "Sent IntelliBI setup link", "Reset IntelliBI password", "Removed HRIntel password")      # 29-Dec-2026: one password per person


def _employees(x: Ctx) -> list:
    pay: dict = {}
    for r in x.c.execute(select(employee_salary).order_by(employee_salary.c.eff, employee_salary.c.id)).mappings():
        if x.sees_pay(r["emp_id"]):
            pay.setdefault(r["emp_id"], []).append([r["eff"], r["reason"], r["ctc"], x.name(r["by_id"])])
    today, out = clock.today(), []
    for e in x.people.values():
        o = {k: e[k] for k in ("id", "name", "dept", "desig", "mgr", "status")}        # the directory everyone has
        if e["id"] in x.scope:
            o.update({k: e[k] for k in ("branch", "doj", "type", "bio", "email", "phone", "lwd", "confirm_on")})
            if x.can["personal"] or e["id"] == x.id:
                o.update({k: e[k] for k in ("dob", "personal_email", "emg_name", "emg_rel", "emg_phone")})
            if x.sees_pay(e["id"]):
                o["pay"] = pay.get(e["id"], [])
                o["ctc"] = next((p[2] for p in reversed(o["pay"]) if p[0] <= today), None)
        out.append(o)
    return out


def _requests(x: Ctx, table) -> list:
    return [dict(r, e=r["emp_id"], can=x.may_decide(r) and r["status"] in OPEN)
            for r in x.c.execute(select(table).order_by(table.c.id.desc())).mappings()
            if r["emp_id"] in x.scope or r["approver"] == x.id]


def _rules(x: Ctx) -> list:
    versions: dict = {}
    for v in x.c.execute(select(rule_version).order_by(rule_version.c.id)).mappings():
        versions.setdefault(v["rule_id"], []).append(dict(v))
    out = []
    for r in x.c.execute(select(rule).order_by(rule.c.id)).mappings():
        def show(v, r=r):
            return dict(id=v["id"], ver=v["ver"], val=text_of(r["fmt"], v["num"], v["text"]), num=v["num"], text=v["text"], scope=v["scope"],
                        target=x.name(v["target"]) if v["scope"] == "Employee" else v["target"], eff=v["eff"], till=v["till"],
                        status=v["status"], reason=v["reason"], by=x.name(v["by_id"]) if v["by_id"] else "System",
                        appr=x.name(v["appr_id"]) if v["appr_id"] else "", at=v["at"][:10], mine=v["by_id"] == x.id, prio=v["prio"])
        mine = versions[r["id"]]
        org = [v for v in mine if v["scope"] == "Organization" and v["status"] in ("Active", "Draft")]
        cur = org[-1] if org else mine[-1]
        out.append(dict(show(cur), id=r["id"], vid=cur["id"], name=r["name"], cat=r["cat"], key=r["key"], src=r["src"],
                        versions=[show(v) for v in mine], pending=next((show(v) for v in mine if v["status"] == "Pending Approval"), None)))
    return out


def _tasks(x: Ctx, add, leaves, regs, rules, shifts, cals, ack, ends, cos=()) -> None:
    today = clock.today()
    for rows, typ, go in ((leaves, "Leave Approval", "lv-apps"), (regs, "Attendance Regularization", "att-reg"), (cos, "Compensatory Off Approval", "lv-apps")):
        for r in rows:
            live = r["status"] in OPEN
            if live and r["approver"] == x.id or not live and r["decided_by"] == x.id and r["decided_at"][:10] >= clock.add_days(today, -60):
                when = r["d"] if "d" in r else r["d1"] + (" to " + r["d2"] if r["d2"] != r["d1"] else "")
                add(r["id"], "approval", "Leave Cancellation" if r["status"] == OPEN[1] else typ, f"{r['id']} · {x.name(r['emp_id'])} · {when}",
                    r["on"], clock.add_days(r["on"], 2), go, {"open": r["id"]}, not live, live)
    if x.can["approveRules"]:
        for r in rules:
            if r["pending"] and (not r["pending"]["mine"] or "Director" in x.roles):
                at = r["pending"]["at"]
                add("T-" + r["id"], "approval", "Rule Approval", f"{r['id']} · {r['name']}", at, clock.add_days(at, 3), "cfg-rules", {"open": r["id"]})
        for s in shifts:
            if s["status"] == "Pending Approval" and (not s["mine"] or "Director" in x.roles):
                add(f"T-SH{s['id']}", "approval", "Shift Approval", f"{s['name']} from {s['eff']}", today, today, "cfg-pol", {"tab": "shift"})
    year = int(today[:4])
    for k in cals:
        y = k["year"]
        if x.can["holApprove"] and k["stage"] == 1:
            add(f"T-HOL{y}", "approval", "Holiday Calendar Review", f"Holiday Calendar {y}", today, today, "lv-hol", {"y": str(y)})
        if x.can["holEdit"] and k["stage"] in (0, 2) and y >= year:
            add(f"T-HOL{y}", "action", "Holiday Calendar", f"Holiday Calendar {y} · {'ready to publish' if k['stage'] else 'set the dates and submit'}",
                today, f"{year}-12-31", "lv-hol", {"y": str(y)})
    if not ack:
        on = max(x.me["created_at"][:10] or today, x.me["doj"] or "")
        add("T-ACK", "action", "Policy Acknowledgement", "Attendance and Working Hours Policy", on, clock.add_days(on, 7), "ws-pol", {})   # 29-Dec-2026: the policy has its own page
    asked = {e for e, in x.c.execute(select(probation_review.c.emp_id).where(probation_review.c.status == "Pending Approval"))}
    for e in x.people.values():
        if e["status"] == "Probation" and e["id"] not in asked | {x.id} and (e["mgr"] == x.id or x.can["decideAll"]):
            end = ends.get(e["id"], "9999")
            if end <= clock.add_days(today, 30):
                add("T-PRB" + e["id"], "action", "Probation Review", f"{e['name']} · probation ends {end}", clock.add_days(end, -30), end, "onb-join", {"tab": "prob"})


def _own(x: Ctx, m: dict) -> dict:
    """29-Dec-2026: a month goes out with the signed-in person's own deduction lines (payroll.own_month)."""
    from . import payroll
    m["ded"] = payroll.own_month(x, m["m"])
    return m


def build(x: Ctx) -> dict:
    c, today, wide = x.c, clock.today(), bool(set(x.letters) & set("DHF"))
    leaves, regs, rules = _requests(x, leave_app), _requests(x, regularization), _rules(x)
    cos = _requests(x, comp_off)                           # Compensatory Off claims: the same visibility as leave
    S, v = Shifts(c), Rules(c).values(today)
    shifts = [dict(id=s["id"], code=s["code"], name=s["name"], start=s["start_m"], end=s["end_m"], brk=s["brk"], off=s["off_days"], eff=s["eff"],
                   till=s["till"], status=s["status"], note=s["note"], mine=s["by_id"] == x.id)
              for s in c.execute(select(shift).order_by(shift.c.id)).mappings()]
    cals = []
    for y, stage in c.execute(select(holiday_cal.c.year, holiday_cal.c.stage).order_by(holiday_cal.c.year)).all():
        rows = c.execute(select(holiday).where(holiday.c.year == y).order_by(holiday.c.d == "", holiday.c.d, holiday.c.id)).mappings()
        if stage == 3 or x.can["holEdit"] or x.can["holApprove"]:
            cals.append(dict(year=y, stage=stage, rows=[dict(r) for r in rows]))
    ack = c.execute(select(policy_ack.c.at).where(policy_ack.c.emp_id == x.id, policy_ack.c.policy == "attendance-v1")).scalar() or ""
    ack_comm = c.execute(select(policy_ack.c.at).where(policy_ack.c.emp_id == x.id, policy_ack.c.policy == "comm-v1")).scalar() or ""
    first = c.execute(select(func.min(attendance_day.c.d)).where(attendance_day.c.emp_id.in_(x.scope))).scalar() or today
    months, m = [], today[:7]
    while m >= first[:7]:
        months.append(m)
        m = clock.add_months(m + "-01", -1)[:7]
    hist = c.execute(select(employee_history).order_by(employee_history.c.eff.desc(), employee_history.c.id.desc())).mappings()
    ends, tasks = onboarding.prob_ends(c, Rules(c), x.people), []

    def add(i, kind, typ, title, on, due, go, p, done=False, move=False):
        tasks.append(dict(id=i, kind=kind, type=typ, title=title, on=on, due=due, go=go, p=p, done=done, move=move))
    _tasks(x, add, leaves, regs, rules, shifts, cals, ack, ends, cos)
    more = modules.snap(x, add)
    out = dict(
        today=today, me=x.id, letters=x.letters, roles=sorted(x.roles), can=x.can, scope=sorted(x.scope), emp=_employees(x),
        cfg=dict(time12=bool(get_setting(c, "time12")), emailMode=x.cfg.get("email_mode", "log"), demo=bool(x.cfg.get("demo")),
                 sso=x.cfg.get("sso_mode", "off")), rv=v,           # 29-Dec-2026: off | shadow | enforce (the Users page follows it)
        shifts=shifts, myShift={e: S.of(x.people[e], today).code for e in x.scope},
        # weekly hours adjustment: the people it applies to today (the most minutes one day may use, 0 = no limit)
        wadj={e: lim for e in x.scope if (lim := S.adjustment(x.people[e], today)) is not None},
        alloc=[dict(r, name=x.name(r["target"]) if r["level"] == "Employee" else r["target"])
               for r in c.execute(select(shift_alloc).order_by(shift_alloc.c.id)).mappings()] if wide else [],
        hol={h["d"]: h["name"] for k in cals if k["stage"] == 3 for h in k["rows"] if h["d"] and h["mand"] == "Mandatory"}, cals=cals,
        leaveTypes=[dict(r) for r in c.execute(select(leave_type).order_by(leave_type.c.sort)).mappings()], leaves=leaves, regs=regs,
        bal=balances(c, x.scope), co=cos, coBal=compoff.balances(c, sorted(x.scope)),
        history=[dict(e=h["emp_id"], eff=h["eff"], kind=h["kind"], detail=h["detail"]) for h in hist if h["emp_id"] in x.scope],
        months=months or [today[:7]], data=[_own(x, month(x, k)) for k in (months or [today[:7]])[:MONTHS]], coverage=coverage(c),
        hasPunches=bool(c.execute(select(raw_punch.c.id).limit(1)).first()),
        rules=rules if wide or "S" in x.letters else [], tasks=tasks + more.pop("steps"), ack=ack, ackComm=ack_comm, roleList=ROLES,
        probEnds={e: d for e, d in ends.items() if e in x.scope and x.people[e]["status"] == "Probation"}, **more)
    if x.can["bioMap"]:
        out["unmapped"] = unmapped(c)
    if x.can["audit"]:                                    # a Super Admin sees technical entries, not HR records
        rows = c.execute(select(audit_log).order_by(audit_log.c.id.desc()).limit(1000)).mappings()
        out["audit"] = [dict(at=r["at"], by=r["by_name"], act=r["act"], rec=r["rec"], was=r["was"], now=r["now"], e=r["emp_id"])
                        for r in rows if wide or not r["emp_id"] or r["act"] in LOGIN_ACTS]
    if set(x.letters) & set("DS"):
        out["caps"] = {k: sorted(v) for k, v in CAPS.items()}
    if x.can["users"]:
        users = {r["emp_id"]: r for r in c.execute(select(app_user)).mappings()}
        out["users"] = []
        # 29-Dec-2026: one password per person. While the IntelliBI sign-in is on, a login needs no password of HRIntel's own, so
        # "Password Not Set" no longer applies; `lp` marks a login that still has one (or a waiting HRIntel link) for the Director to remove.
        sso, keep = x.cfg.get("sso_mode", "off") != "off", set(x.cfg.get("sso_keep") or []) | {x.id}      # the same people service.user_clear_passwords keeps
        for e in x.people.values():
            u = users.get(e["id"])
            st = "No Login" if not u else "Disabled" if not u["active"] else "Active" if u["hash"] or x.cfg.get("demo") or sso else "Password Not Set"
            out["users"].append(dict(id=e["id"], name=e["name"], dept=e["dept"], status=e["status"], email=u["email"] if u else e["email"], st=st,
                                     roles=[r for r in u["roles"].split(",") if r] if u else [], last=u["last_login"] if u else "",
                                     lp=bool(sso and u and (u["hash"] or u["setup_hash"]) and e["id"] not in keep), work=e["email"]))
    if x.can["integ"] or x.can["refresh"]:
        runs = c.execute(select(sync_run).order_by(sync_run.c.id.desc()).limit(20)).mappings()
        out["sync"] = dict(source=x.cfg.get("attendance_source", "none"), every=x.cfg.get("refresh_minutes"), runs=[dict(r) for r in runs])
    if x.can["notices"]:
        out["notices"] = [dict(id=n["id"], at=n["at"], event=n["event"], to=n["to_addr"], cc=n["cc_addr"], subject=n["subject"], body=n["body"],
                               status=n["status"], error=n["error"], e=n["emp_id"])
                          for n in c.execute(select(notification).order_by(notification.c.id.desc()).limit(500)).mappings()]
    return out
