"""
The modules beside employees, attendance and leave, in one list: their actions, screens data, tasks and the values a
new or older database is missing. Quick links and the notification switches are small enough to live here.
"""
from __future__ import annotations

import json
import re

from sqlalchemy import delete, func, insert, select, update

from . import clock, doc_import, documents, flow, hiring, letters, offboarding, onboarding, payroll, performance, roster, seed, service
from .access import Ctx, Refuse
from .schema import (leave_type, check_item, check_template, criteria_set, doc_template, doc_version, incentive_rule, leave_app, notification_rule, quick_link, regularization, rule,
                     rule_version, salary_structure)
from .service import audit, one, txt

DR, SAMPLE = "Draft", "Sample value. Awaiting your rule"
# id, name, category, key, number, format, source (the same columns as seed.RULES, always as a draft)
COMP = "Loaded with HRIntel from the approved proposal (24-Dec-2026)"
COMP_RULES = [("R-LVE-005", "Compensatory Off Per Holiday Worked", "Leave", "compOffDays", 1.5, "{n} days for each designated holiday worked", COMP),
              ("R-LVE-006", "Minimum Time Worked For Compensatory Off", "Leave", "compOffMin", 270, "{n} minutes of effective working time on the holiday", COMP),
              ("R-LVE-007", "Compensatory Off Needs Approval", "Leave", "compOffApproval", 1, "{n} (1 = the Reporting Manager approves, 0 = credited automatically)", COMP),
              ("R-LVE-008", "Compensatory Off Validity", "Leave", "compOffExpiry", 0, "{n} days after the credit (0 = no expiry)", COMP)]
RULES = [("R-LVE-004", "Earned Leave Encashment At Exit", "Leave", "elEncash", 1, "{n} (1 = encashed at gross ÷ pay days, 0 = not encashed)", SAMPLE),
         ("R-PAY-008", "Professional Tax", "Payroll", "pt", 200, "₹{n} per month", "Existing salary sheet. Finance validation required"),
         ("R-PAY-009", "Professional Tax In February", "Payroll", "ptFeb", 300, "₹{n}", "Maharashtra slab. Finance validation required"),
         ("R-PAY-010", "Provident Fund Deducted", "Payroll", "pfPct", 24, "{n}% of Basic", "Company practice (salary sheet), owner 22 Dec 2026. Accountant to confirm"),
         ("R-PAY-011", "Provident Fund Ceiling", "Payroll", "pfCap", 6000, "At most ₹{n} per month", "Company practice (salary sheet), owner 22 Dec 2026. Accountant to confirm"),
         ("R-PAY-012", "Employee ESIC", "Payroll", "esicPct", 0.75, "{n}% of earned gross", "Applicability to be confirmed"),
         ("R-PAY-013", "ESIC Wage Limit", "Payroll", "esicLimit", 21000, "Monthly gross up to ₹{n}", "Applicability to be confirmed"),
         ("R-INC-001", "Minimum Achievement For Incentives", "Incentives", "incMin", 60, "{n}% of target", SAMPLE),
         ("R-PRF-001", "Attendance Negative Point", "Performance", "attNeg", 1, "{n} point(s) off the attendance score when a month is above the shortfall threshold",
          "Approved principle; the number of points is a sample")]
PARTS = [["Basic", 50], ["House Rent Allowance", 20], ["Leave Travel Allowance", 5], ["Consolidated Allowance", 25]]
INC_RULES = [("Team Target Slab (Sample)", "fixed", "admissions", [[80, 5000], [100, 15000], [120, 25000]]), ("Individual Conversion (Sample)", "unit", "admissions", [[60, 1000], [100, 1500]]),
             ("Revenue Percentage (Sample)", "percent", "rupees of revenue", [[60, 1], [100, 2]])]
# event, trigger, recipient, frequency, copy to the manager, copy to HR
EVENTS = [("Late Arrival", "Punch-in after the shift start plus grace", "Employee", "Once per day", True, True), ("Early Departure", "Punch-out before the shift end", "Employee", "Once per day", True, False),
          ("Missing Punch-In", "No punch-in on a completed day", "Employee", "Once per day", True, False), ("Missing Punch-Out", "No punch-out on a completed day", "Employee", "Once per day", True, False),
          ("Insufficient Working Hours", "Daily hours below the requirement", "Employee", "Once per day", False, False), ("Shortfall Fine", "Second tolerance shortfall in a week", "Employee", "Per event", False, False),
          ("Repeated Violations", "Monthly shortfalls above the threshold", "Employee", "Once per month", True, True), ("Pending Approval", "A request waits longer than its deadline", "Approver", "Once per request", False, False),
          ("Probation Completion", "30 days before the probation ends", "Reporting Manager", "Once", False, True),
          ("Roster Approved", "A weekly roster with the employee is approved or changed", "Employee", "Per event", False, False),
          ("Roster Missing", "On Friday: no roster yet for next week of a flexible-schedule employee", "Reporting Manager", "Once per week", False, False),
          ("Compensatory Off Awaiting Approval", "An employee worked a designated holiday", "Reporting Manager", "Per event", False, False),
          ("Compensatory Off Credited", "A Compensatory Off claim is approved and credited", "Employee", "Per event", False, False)]
FORM = ("Candidate Registration Form", "https://forms.gle/HfSX7jPm1ARDZXXA8", "Google Form")
ONB_FORM = ("Employee Onboarding Form", "https://forms.gle/iCgkeh5BNdpS4fx87", "Google Form")   # sent once the selection is confirmed
LINK_KINDS = ("Google Form", "Google Sheet", "Document", "Website")


DIRECTOR_NAME = "IntelliBI Director"


def name_from_email(c) -> int:
    """A Director whose name was made from their login e-mail (it has an @) is shown as IntelliBI Director.
    A name a person typed, and the login e-mail itself, are never changed."""
    n = 0
    for eid, name, roles in c.execute(select(service.employee.c.id, service.employee.c.name, service.app_user.c.roles)
                                      .join(service.app_user, service.app_user.c.emp_id == service.employee.c.id)):
        if "@" in (name or "") and "Director" in str(roles).split(","):
            c.execute(update(service.employee).where(service.employee.c.id == eid).values(name=DIRECTOR_NAME))
            c.execute(insert(service.audit_log).values(at=clock.stamp(), by_id=eid, by_name=DIRECTOR_NAME, act="Changed name",
                                                       rec=f"Employee {eid}", was=name[:500], now=DIRECTOR_NAME, emp_id=eid))
            n += 1
    return n


def seed_missing(c) -> None:
    """Idempotent, on every start: a database from an earlier version gets what the newer modules need."""
    name_from_email(c)
    seed.fill_company_years(c)
    at, have = clock.stamp(), {r for r, in c.execute(select(rule.c.id))}
    for rid, name, cat, key, num, fmt, src in RULES:
        if rid not in have:
            c.execute(insert(rule).values(id=rid, name=name, cat=cat, key=key, fmt=fmt, src=src))
            c.execute(insert(rule_version).values(rule_id=rid, ver=0, scope="Organization", target="", num=num, text="", prio=10, eff="2026-10-01", till="", status=DR, at=at,
                                                  reason="Sample value until the rule is decided"))
    for rid, name, cat, key, num, fmt, src in COMP_RULES:          # the Compensatory Off rules arrive approved (your proposal, 24-Dec-2026)
        if rid not in have:
            c.execute(insert(rule).values(id=rid, name=name, cat=cat, key=key, fmt=fmt, src=src))
            c.execute(insert(rule_version).values(rule_id=rid, ver=1, scope="Organization", target="", num=num, text="", prio=10, eff="2026-10-01", till="", status="Active", at=at, reason=src))
    c.execute(update(leave_type).where(leave_type.c.code == "CO", leave_type.c.status == DR, leave_type.c.basis == "Pending policy").values(
        status="Active", basis="Earned by working on a designated holiday (1.5 days each, see Configuration > Rules)"))
    empty = lambda t: not c.execute(select(func.count()).select_from(t)).scalar()  # noqa: E731
    if empty(check_template):
        c.execute(insert(check_template), [dict(kind=k, sort=9000 if r == "last" else i * 10, name=n, owner=o, days=d, rule=r, active=True) for i, (k, n, o, d, r) in enumerate(onboarding.CHECKS)])
    known = {n for n, in c.execute(select(doc_template.c.id))}
    for i, (tid, name, sign, grp, mode, res) in enumerate(documents.TEMPLATES):
        if tid not in known:
            c.execute(insert(doc_template).values(id=tid, name=name, sign=sign, grp=grp, mode=mode, restricted=res, sort=i))
            if mode == "letter":
                c.execute(insert(doc_version).values(tpl=tid, ver=1, text=letters.STANDARD[name], status=DR, at=at, reason="Standard text of HRIntel, to be checked and approved"))
    if empty(salary_structure):
        c.execute(insert(salary_structure).values(id="STR-0001", name="Sample Structure", scope="Organization", target="", eff="2026-10-01", till="", parts=json.dumps(PARTS), status=DR, at=at,
                                                  reason="From the existing offer letters. To be confirmed"))
    if empty(criteria_set):
        c.execute(insert(criteria_set).values(id="CRT-0001", name="Sample Criteria", scope="Organization", target="", items=json.dumps(performance.CRITERIA), status=DR, at=at,
                                              reason="Sample criteria and weights"))
    if empty(incentive_rule):
        for i, (name, mode, unit, slabs) in enumerate(INC_RULES, 1):
            c.execute(insert(incentive_rule).values(id=f"IR-{i:04d}", name=name, scope="Organization", target="", mode=mode, unit=unit, slabs=json.dumps(slabs), cap=None, status=DR, at=at, reason=SAMPLE))
    have = {e for e, in c.execute(select(notification_rule.c.event))}     # a newer release adds its events to an existing database
    new = [dict(event=e, sort=i, trig=t, to=w, freq=f, active=True, cc_mgr=m, cc_hr=h) for i, (e, t, w, f, m, h) in enumerate(EVENTS) if e not in have]
    if new:
        c.execute(insert(notification_rule), new)
    if empty(quick_link) and not c.execute(select(service.audit_log.c.id).where(service.audit_log.c.act == "Removed quick link").limit(1)).first():
        c.execute(insert(quick_link).values(title=FORM[0], url=FORM[1], kind=FORM[2], on=True, sort=1))
    removed = {r for r, in c.execute(select(service.audit_log.c.rec).where(service.audit_log.c.act == "Removed quick link"))}
    if ONB_FORM[0] not in removed and not c.execute(select(quick_link.c.id).where(quick_link.c.url == ONB_FORM[1])).first():
        c.execute(insert(quick_link).values(title=ONB_FORM[0], url=ONB_FORM[1], kind=ONB_FORM[2], on=True,
                                            sort=(c.execute(select(func.max(quick_link.c.sort))).scalar() or 0) + 1))


# ── quick links and notification switches ───────────────────────────────────
def ql_save(x: Ctx, d: dict):
    x.need("links")
    url = txt(d, "url", "the link", 1, 500)
    if not re.fullmatch(r"https://[^\s/]+\.[^\s]+", url):
        raise Refuse("Enter a full link starting with https://", "url")
    v = dict(title=txt(d, "title", "a title", 1, 120), url=url, kind=d.get("kind") if d.get("kind") in LINK_KINDS else "Website")
    if d.get("id"):
        old = one(x.c, quick_link, d["id"])
        x.c.execute(update(quick_link).where(quick_link.c.id == old["id"]).values(**v))
    else:
        x.c.execute(insert(quick_link).values(on=True, sort=(x.c.execute(select(func.max(quick_link.c.sort))).scalar() or 0) + 1, **v))
    audit(x, "Saved quick link", v["title"], now=url)
    return "Quick Link saved."


def ql_step(x: Ctx, d: dict):
    x.need("links")
    q, to = one(x.c, quick_link, d.get("id")), d.get("to")
    if to == "toggle":
        x.c.execute(update(quick_link).where(quick_link.c.id == q["id"]).values(on=not q["on"]))
    elif to == "remove":
        x.c.execute(delete(quick_link).where(quick_link.c.id == q["id"]))
        audit(x, "Removed quick link", q["title"], q["url"])
        return "Quick Link removed."
    elif to in ("up", "down"):
        rows = [r for r, in x.c.execute(select(quick_link.c.id).order_by(quick_link.c.sort, quick_link.c.id))]
        i = rows.index(q["id"])
        j = i + (1 if to == "down" else -1)
        if 0 <= j < len(rows):
            rows[i], rows[j] = rows[j], rows[i]
        for n, r in enumerate(rows, 1):
            x.c.execute(update(quick_link).where(quick_link.c.id == r).values(sort=n))
        return ""
    else:
        raise Refuse("Unknown action.")
    audit(x, "Changed quick link", q["title"], "Enabled" if q["on"] else "Disabled", "Disabled" if q["on"] else "Enabled")
    return "Quick Link changed."


def ntf_save(x: Ctx, d: dict):
    x.need("tplEdit")
    r = x.c.execute(select(notification_rule).where(notification_rule.c.event == str(d.get("event")))).mappings().first()
    if not r:
        raise Refuse("This event does not exist.")
    v = {k: bool(d.get(k)) for k in ("active", "cc_mgr", "cc_hr")}
    x.c.execute(update(notification_rule).where(notification_rule.c.event == r["event"]).values(**v))
    show = lambda z: f"{'On' if z['active'] else 'Off'} · Cc: " + (", ".join(n for k, n in (("cc_mgr", "Manager"), ("cc_hr", "HR")) if z[k]) or "none")  # noqa: E731
    audit(x, "Changed notification rule", r["event"], show(r), show(v))
    return "Notification rule saved. It applies to new notices."


def ack(x: Ctx, d: dict):
    """The policy acknowledgement also closes the onboarding activity of the employee."""
    msg = service.acknowledge(x, d)
    if str((d or {}).get("policy") or "attendance-v1") != "attendance-v1":
        return msg                                        # the Internal Communication Policy is acknowledged on its own; it does not touch onboarding
    from .schema import onb_case
    for r, in x.c.execute(select(onb_case.c.id).where(onb_case.c.emp_id == x.id)).all():
        onboarding.auto(x, "ONB", r, "Policy Acknowledgement")
    return msg


PARTS_OF_SNAP = (hiring, onboarding, offboarding, payroll, documents, doc_import, performance, roster)
ACTIONS: dict = {**service.ACTIONS, "policy.ack": ack, "ql.save": ql_save, "ql.step": ql_step, "ntf.save": ntf_save}
for _m in (flow, *PARTS_OF_SNAP):
    ACTIONS.update(_m.ACTIONS)


def snap(x: Ctx, add) -> dict:
    """The data of all modules; `add` receives their tasks."""
    steps, out = flow.Steps(x), {}
    for m in PARTS_OF_SNAP:
        part = m.snap(x, steps)
        out.update(part)
        if hasattr(m, "tasks"):
            m.tasks(x, part, add)
    c = x.c
    out["ql"] = [dict(id=q["id"], title=q["title"], url=q["url"], kind=q["kind"], on=bool(q["on"])) for q in c.execute(select(quick_link).order_by(quick_link.c.sort)).mappings()
                 if q["on"] or x.can["links"]]
    if x.can["tplView"]:
        out["ntf"] = [dict(r) for r in c.execute(select(notification_rule).order_by(notification_rule.c.sort)).mappings()]
        from .schema import workflow
        wf: dict = {}
        for w in c.execute(select(workflow).order_by(workflow.c.id)).mappings():
            wf.setdefault(w["kind"], []).append(dict(id=w["id"], ver=w["ver"], levels=json.loads(w["levels"]), status=w["status"], by=x.name(w["by_id"]), at=w["at"][:10], reason=w["reason"],
                                                     **steps.of("workflow", str(w["id"]))))
        out["wf"] = [dict(kind=k, name=v[0], levels=flow.levels(c, k), first=v[3], last=v[4], fixed=k in flow.FIXED, versions=wf.get(k, [])) for k, v in flow.KINDS.items()]
        out["wfRoles"] = list(flow.APPROVERS)
    if x.can["mi"]:                                      # organization-wide: every open step and request, whoever holds it
        from .schema import approval_step
        late = [dict(type=flow.KINDS[s["kind"]][0] + " Approval", title=s["title"], to=s["approver"], due=s["due"])
                for s in c.execute(select(approval_step).where(approval_step.c.status == "Pending", approval_step.c.due < clock.today())).mappings()]
        for t, n in ((leave_app, "Leave Approval"), (regularization, "Attendance Regularization")):
            late += [dict(type=n, title=f"{r['id']} · {x.name(r['emp_id'])}", to=r["approver"], due=clock.add_days(r["on"], 2))
                     for r in c.execute(select(t).where(t.c.status.in_(("Pending", "Cancellation Requested")), t.c.on < clock.add_days(clock.today(), -2))).mappings()]
        gone = {r["id"] for r in out["onb"] if r["status"] != "In Progress"} | {r["id"] for r in out["res"] if r["status"] != "Approved" or r["exit"] == "Completed"}
        for i in c.execute(select(check_item).where(check_item.c.done_at == "", check_item.c.due < clock.today(), check_item.c.rule != "auto", check_item.c.kind != "VER")).mappings():
            if i["rec"] not in gone:
                late.append(dict(type="Onboarding Activity" if i["kind"] == "ONB" else "Exit Activity", title=f"{i['rec']} · {i['name']}", to=i["owner"], due=i["due"]))
        out["overdue"] = sorted(late, key=lambda z: z["due"])
    out["steps"] = steps.tasks()
    return out
