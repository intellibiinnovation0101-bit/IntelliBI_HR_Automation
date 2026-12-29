"""Joining: onboarding checklist, background verification, induction and KT sessions, probation and confirmation.

A checklist row belongs to a team (its owner). HR may work on every row except the ones of Finance; the others only on
their own. A row with a rule is special: "last" stays locked until all others are done, "access" opens on the last
working date, "auto" is closed by HRIntel when the work behind it is finished.
"""
from __future__ import annotations

from sqlalchemy import func, insert, select, update

from . import clock, documents, flow
from .access import Ctx, Forbidden, Refuse
from .rules import Rules
from .schema import candidate, candidate_event, check_item, check_template, employee, onb_case, probation_review, training, verification
from .service import audit, date, emp_save, history, minutes, next_id, number, one, txt

OWNERS = ("HR", "Finance", "HR / Finance", "IT / Administration", "Administration", "Department Head", "Reporting Manager", "Employee")
# kind, name, owner, days from the joining date (ONB) or the last working date (EXIT), rule
CHECKS = [
    ("ONB", "Offer Letter Acceptance", "HR", -7, ""), ("ONB", "Employee Document Collection", "HR", -7, ""), ("ONB", "Background Verification", "HR", -7, "auto"),
    ("ONB", "Employee ID Creation", "HR", -7, "auto"), ("ONB", "Official Email Creation", "IT / Administration", 0, ""),
    ("ONB", "Application Access Allocation", "IT / Administration", 0, ""), ("ONB", "Asset Allocation", "Administration", 0, ""), ("ONB", "Department Tagging", "HR", 0, ""),
    ("ONB", "Reporting Manager Allocation", "HR", 0, ""), ("ONB", "Shift Allocation", "HR", 0, ""), ("ONB", "Attendance Registration", "HR", 0, ""),
    ("ONB", "Salary Structure Allocation", "HR / Finance", 0, ""), ("ONB", "Induction Scheduling", "HR", 3, ""), ("ONB", "KT Scheduling", "Department Head", 3, ""),
    ("ONB", "Policy Acknowledgement", "Employee", 3, "auto"), ("ONB", "Onboarding Completion", "HR", 7, "last"),
    ("EXIT", "Knowledge Transfer Completion", "Department Head", -5, ""), ("EXIT", "Handover Documentation", "Employee", -5, ""),
    ("EXIT", "Pending Task Handover", "Reporting Manager", -3, ""), ("EXIT", "Company Asset Return", "Administration", 0, ""),
    ("EXIT", "Department Clearance", "Department Head", 0, ""), ("EXIT", "Finance Clearance", "Finance", 0, ""),
    ("EXIT", "Application Access Revocation", "IT / Administration", 0, "access"), ("EXIT", "Official Email Access Revocation", "IT / Administration", 0, "access"),
    ("EXIT", "Exit Interview", "HR", -2, ""), ("EXIT", "Employee Feedback", "HR", -2, ""), ("EXIT", "Full & Final Settlement", "Finance", 30, "auto"),
    ("EXIT", "Experience Letter Generation", "HR", 3, "auto"), ("EXIT", "Relieving Letter Generation", "HR", 3, "auto"),
    ("VER", "Identity Verification", "HR", 0, ""), ("VER", "Address Verification", "HR", 0, ""), ("VER", "Education Verification", "HR", 0, ""),
    ("VER", "Previous Employment Verification", "HR", 0, ""), ("VER", "Experience Verification", "HR", 0, ""), ("VER", "Reference Verification", "HR", 0, ""),
    ("VER", "Other Required Checks", "HR", 0, "")]
SESSIONS = ["Company Induction", "HR Policy Orientation", "Department Induction", "Process Training", "Application Training", "Role-Specific Training",
            "Knowledge Transfer Session"]
VER_STATES = ("Pending", "In Progress", "Verified", "Not Required", "Discrepancy Found")
OUTCOMES = ("Confirm", "Extend Probation", "Refer To Management")


# ── checklists (also used by offboarding) ───────────────────────────────────
def make_list(c, kind: str, rec: str, base: str) -> None:
    rows = c.execute(select(check_template).where(check_template.c.kind == kind, check_template.c.active.is_(True)).order_by(check_template.c.sort)).mappings()
    c.execute(insert(check_item), [dict(kind=kind, rec=rec, sort=r["sort"], name=r["name"], owner=r["owner"], due=clock.add_days(base, r["days"]), rule=r["rule"]) for r in rows])


def owns(x: Ctx, owner: str, emp: str, dept: str, mgr: str) -> bool:
    """The team that has to do it."""
    return ("HR" in owner and x.can["hire"] or "Finance" in owner and x.can["finTasks"] or "Administration" in owner and x.can["itTasks"]
            or owner == "Employee" and x.id == emp or owner == "Reporting Manager" and x.id == mgr
            or owner == "Department Head" and ("Department Head" in x.roles and x.me["dept"] == dept or x.id == mgr))


def may_tick(x: Ctx, owner: str, emp: str, dept: str, mgr: str) -> bool:
    return owns(x, owner, emp, dept, mgr) or x.can["hire"] and owner != "Finance"


def auto(x: Ctx, kind: str, rec: str, name: str) -> None:
    x.c.execute(update(check_item).where(check_item.c.kind == kind, check_item.c.rec == rec, check_item.c.name == name, check_item.c.done_at == "")
                .values(done_by=x.id, done_at=clock.stamp()))


def tick(x: Ctx, i: dict, others: list, ok: bool, lwd: str = "") -> None:
    if i["rule"] == "auto":
        raise Refuse("HRIntel closes this activity when the work behind it is finished.")
    if ok and i["rule"] == "last" and any(not o["done_at"] for o in others if o["id"] != i["id"]):
        raise Refuse("Complete all other activities before closing the onboarding.")
    if ok and i["rule"] == "access" and clock.today() < lwd:
        raise Refuse(f"Access can be revoked only from the last working date, {documents.nice(lwd)}.")
    x.c.execute(update(check_item).where(check_item.c.id == i["id"]).values(done_by=x.id if ok else "", done_at=clock.stamp() if ok else ""))


def items(c, kind: str, rec: str) -> list:
    return [dict(r) for r in c.execute(select(check_item).where(check_item.c.kind == kind, check_item.c.rec == rec).order_by(check_item.c.sort, check_item.c.id)).mappings()]


def chk_save(x: Ctx, d: dict):
    """The standard checklist. Lists already running keep their rows."""
    x.need("workflow")
    kind, rule = d.get("kind"), ""
    old = one(x.c, check_template, d["id"]) if d.get("id") else None
    if old:
        kind, rule = old["kind"], old["rule"]
    if kind not in ("ONB", "EXIT", "VER"):
        raise Refuse("Select the checklist.")
    if d.get("owner") not in OWNERS:
        raise Refuse("Select the responsible team.", "owner")
    name, days = txt(d, "name", "the activity", 3, 120), number(d, "days", -60, 90)
    if rule and (name != old["name"] or not d.get("active", True)):
        raise Refuse("HRIntel works with this activity itself. Only its team and days can change.", "name")
    v = dict(name=name, owner=d["owner"], days=int(days or 0), active=bool(d.get("active", True)))
    if old:
        x.c.execute(update(check_template).where(check_template.c.id == old["id"]).values(**v))
    else:
        top = x.c.execute(select(func.max(check_template.c.sort)).where(check_template.c.kind == kind, check_template.c.rule != "last")).scalar() or 0
        x.c.execute(insert(check_template).values(kind=kind, sort=top + 10, rule="", **v))
    audit(x, "Changed checklist", {"ONB": "Onboarding", "EXIT": "Exit", "VER": "Verification"}[kind], old["name"] if old else "—", f"{name} · {v['owner']} · {v['days']} days")
    return "Checklist saved. It applies to new cases."


# ── onboarding ──────────────────────────────────────────────────────────────
def start(x: Ctx, o: dict, c: dict) -> str:
    oid = next_id(x.c, onb_case, "ONB")
    x.c.execute(insert(onb_case).values(id=oid, cand=c["id"], offer=o["id"], name=c["name"], desig=o["desig"], dept=o["dept"], doj=o["doj"], mgr=o["mgr"], status="In Progress",
                                        on=clock.today()))
    make_list(x.c, "ONB", oid, o["doj"])
    auto(x, "ONB", oid, "Offer Letter Acceptance")
    for i, r in enumerate(x.c.execute(select(check_template).where(check_template.c.kind == "VER", check_template.c.active.is_(True)).order_by(check_template.c.sort)).mappings().all()):
        x.c.execute(insert(verification).values(case_id=oid, sort=i, name=r["name"], status="Pending"))
    audit(x, "Started onboarding", oid, now=c["name"])
    return oid


def _case(x: Ctx, key) -> dict:
    o = one(x.c, onb_case, key)
    if o["status"] != "In Progress":
        raise Refuse("This onboarding is already completed.")
    return o


def onb_tick(x: Ctx, d: dict):
    i = one(x.c, check_item, d.get("id"))
    if i["kind"] != "ONB":
        raise Refuse("This record no longer exists.")
    o, ok = _case(x, i["rec"]), bool(d.get("ok"))
    if not may_tick(x, i["owner"], o["emp_id"], o["dept"], o["mgr"]):
        raise Forbidden("This activity belongs to another team.")
    if ok and i["rule"] == "last" and clock.today() < o["doj"]:
        raise Refuse(f"The joining date is {documents.nice(o['doj'])}.")
    tick(x, i, items(x.c, "ONB", o["id"]), ok)
    audit(x, "Completed onboarding activity" if ok else "Reopened onboarding activity", o["id"], now=i["name"], emp=o["emp_id"])
    if ok and i["rule"] == "last":
        x.c.execute(update(onb_case).where(onb_case.c.id == o["id"]).values(status="Completed"))
        _stage(x, o["cand"], "Joined")
        return f"Onboarding of {o['name']} is complete."
    return f"{i['name']}: {'completed' if ok else 'reopened'}."


def _stage(x, cand: str, stage: str) -> None:
    was = x.c.execute(select(candidate.c.stage).where(candidate.c.id == cand)).scalar()
    if was and was != stage:
        x.c.execute(update(candidate).where(candidate.c.id == cand).values(stage=stage))
        x.c.execute(insert(candidate_event).values(cand=cand, at=clock.stamp(), by_id=x.id, kind="Stage", was=was, now=stage, note=""))


def onb_employee(x: Ctx, d: dict):
    """Creates the Employee Master record from the accepted offer."""
    x.need("empEdit")
    o = _case(x, d.get("id"))
    if o["emp_id"]:
        raise Refuse(f"The employee record {o['emp_id']} already exists.")
    if clock.today() < clock.add_days(o["doj"], -7):
        raise Refuse(f"The employee record can be created from {documents.nice(clock.add_days(o['doj'], -7))}, seven days before joining.")
    from .schema import offer
    f, c = one(x.c, offer, o["offer"]), one(x.c, candidate, o["cand"])
    pay = x.can["salaryEdit"]
    res = emp_save(x, dict(name=o["name"], dept=o["dept"], desig=o["desig"], doj=d.get("doj") or o["doj"], mgr=o["mgr"], type=f["type"], branch=f["location"], phone=c["phone"],
                           personal_email=c["email"], email=d.get("email"), bio=d.get("bio"), same_name_ok=d.get("same_name_ok"), **({"ctc": f["ctc"]} if pay else {})))
    eid = res["id"]
    x.c.execute(update(onb_case).where(onb_case.c.id == o["id"]).values(emp_id=eid))
    x.c.execute(update(candidate).where(candidate.c.id == c["id"]).values(emp_id=eid))
    for name in ("Employee ID Creation", "Department Tagging", "Reporting Manager Allocation") + (("Salary Structure Allocation",) if pay else ()) \
            + (("Official Email Creation",) if d.get("email") else ()) + (("Attendance Registration",) if d.get("bio") else ()):
        auto(x, "ONB", o["id"], name)
    return dict(message=f"Employee {eid} created from offer {f['id']}.", id=eid)


def ver_save(x: Ctx, d: dict):
    x.need("hire")
    v, st = one(x.c, verification, d.get("id")), d.get("status")
    o = _case(x, v["case_id"])
    if st not in VER_STATES:
        raise Refuse("Select the status.", "status")
    vals = dict(status=st, note=txt(d, "note", "the finding" if st == "Discrepancy Found" else "", 5 if st == "Discrepancy Found" else 0, 300), by_id=x.id, at=clock.stamp())
    if (d.get("file") or {}).get("data"):
        vals["file"] = documents.put_file(x, d, "ver:" + o["id"])
    x.c.execute(update(verification).where(verification.c.id == v["id"]).values(**vals))
    left = [s for s, in x.c.execute(select(verification.c.status).where(verification.c.case_id == o["id"])) if s not in ("Verified", "Not Required")]
    x.c.execute(update(check_item).where(check_item.c.kind == "ONB", check_item.c.rec == o["id"], check_item.c.name == "Background Verification")
                .values(done_by="" if left else x.id, done_at="" if left else clock.stamp()))
    if x.c.execute(select(candidate.c.stage).where(candidate.c.id == o["cand"])).scalar() == "Offer Accepted":
        _stage(x, o["cand"], "Background Verification")
    audit(x, "Background verification", f"{o['id']} · {v['name']}", v["status"], st, o["emp_id"])
    return f"{v['name']}: {st.lower()}."


# ── sessions ────────────────────────────────────────────────────────────────
def sess_save(x: Ctx, d: dict):
    kind, who = d.get("type"), str(d.get("who") or "")
    if kind not in SESSIONS:
        raise Refuse("Select the session.", "type")
    case = x.c.execute(select(onb_case).where(onb_case.c.id == who)).mappings().first() if who.startswith("ONB") else None
    e = x.people.get(who)
    if not case and not e:
        raise Refuse("Select the employee.", "who")
    dept, mgr = (case or e)["dept"], (case or e)["mgr"]
    if not (x.can["hire"] or kind == SESSIONS[-1] and (x.can["decideAll"] or x.id == mgr or "Department Head" in x.roles and x.me["dept"] == dept or who in x.scope and "M" in x.letters)):
        raise Forbidden("Your role does not include scheduling this session.")
    by, on, at = x.people.get(str(d.get("by_id") or "")), date(d, "on", "the date"), minutes(d, "at")
    if not by or by["status"] == "Relieved":
        raise Refuse("Select the trainer.", "by_id")
    if on < clock.today() or clock.weekday(on) == 6:
        raise Refuse("Choose a working day from today onwards.", "on")
    sid = next_id(x.c, training, "SES")
    x.c.execute(insert(training).values(id=sid, type=kind, who=(case or e)["name"], emp_id=case["emp_id"] if case else e["id"], case_id=who if case else "", by_id=by["id"], on=on,
                                        at=f"{at // 60:02d}:{at % 60:02d}" if at is not None else "", status="Scheduled"))
    if case:
        auto(x, "ONB", who, "KT Scheduling" if kind == SESSIONS[-1] else "Induction Scheduling")
    audit(x, "Scheduled session", sid, now=f"{kind} · {(case or e)['name']}")
    return f"{kind} scheduled for {documents.nice(on)}. {by['name']} sees it under My Tasks."


def sess_done(x: Ctx, d: dict):
    s, to = one(x.c, training, d.get("id")), "Cancelled" if d.get("to") == "Cancelled" else "Completed"
    if not (x.can["hire"] or s["by_id"] == x.id):
        raise Forbidden("This session is not assigned to you.")
    if s["status"] != "Scheduled":
        raise Refuse("This session is already closed.")
    if to == "Completed" and s["on"] > clock.today():
        raise Refuse("The session has not taken place yet.")
    x.c.execute(update(training).where(training.c.id == s["id"]).values(status=to, fb=txt(d, "reason", "the feedback", 3, 500)))
    audit(x, f"{to} session", s["id"], s["status"], s["type"], s["emp_id"])
    return f"Session {to.lower()}."


# ── probation ───────────────────────────────────────────────────────────────
def prob_ends(c, R: Rules, people: dict) -> dict:
    """The last day of probation: by the rule, or the approved extension."""
    today = clock.today()
    out = {e["id"]: clock.add_days(clock.add_months(e["doj"], int(R.value("probMonths", today, e))), -1) for e in people.values() if e["type"] != "Intern" and e["doj"]}
    for r in c.execute(select(probation_review).where(probation_review.c.status == "Approved", probation_review.c.new_end != "").order_by(probation_review.c.id)).mappings():
        if r["emp_id"] in out:
            out[r["emp_id"]] = r["new_end"]
    return out


def prob_save(x: Ctx, d: dict):
    e = x.people.get(str(d.get("emp") or ""))
    if not e or e["id"] == x.id or not (e["mgr"] == x.id or x.can["hire"] and x.first_approver(e["id"]) != ""):
        raise Forbidden("The probation review is done by the reporting manager or HR.")
    if e["status"] != "Probation":
        raise Refuse("This employee is not on probation.")
    if d.get("outcome") not in OUTCOMES:
        raise Refuse("Select the recommendation.", "outcome")
    if x.c.execute(select(probation_review.c.id).where(probation_review.c.emp_id == e["id"], probation_review.c.status == "Pending Approval")).first():
        raise Refuse("A review of this probation is already waiting for approval.")
    rating, end = number(d, "rating", 1, 5), prob_ends(x.c, Rules(x.c), x.people)[e["id"]]
    if rating is None:
        raise Refuse("Select the rating.", "rating")
    new = date(d, "new_end", "the new end of probation") if d["outcome"] == "Extend Probation" else ""
    if new and not end < new <= clock.add_months(end, 6):
        raise Refuse(f"Choose a date after {documents.nice(end)}, at most six months later.", "new_end")
    rid = next_id(x.c, probation_review, "PRB")
    x.c.execute(insert(probation_review).values(id=rid, emp_id=e["id"], by_id=x.id, on=clock.today(), outcome=d["outcome"], new_end=new, rating=rating,
                                                note=txt(d, "note", "comments", 10, 500), status="Pending Approval"))
    s = flow.start(x, "probation", rid, f"{e['name']} · {d['outcome']}", e["id"])
    audit(x, "Submitted probation review", rid, now=d["outcome"], emp=e["id"])
    return f"Review sent to {x.name(s['approver'])} for approval."


def _prob_hook(x, rec, event, step, d):
    if event == "step":
        return None
    r = one(x.c, probation_review, rec)
    x.c.execute(update(probation_review).where(probation_review.c.id == rec).values(status="Approved" if event == "approved" else "Rejected"))
    if event != "approved":
        return "Review rejected. The probation continues."
    e, end = x.people[r["emp_id"]], prob_ends(x.c, Rules(x.c), x.people).get(r["emp_id"], clock.today())
    if r["outcome"] == "Confirm":
        eff = max(clock.add_days(end, 1), clock.today()) if end >= clock.today() else clock.add_days(end, 1)
        x.c.execute(update(employee).where(employee.c.id == e["id"]).values(status="Active", confirm_on=eff))
        history(x, e["id"], eff, "Confirmation", "Probation completed and employment confirmed")
        letter, on = "Confirmation Letter", eff
    elif r["outcome"] == "Extend Probation":
        history(x, e["id"], r["on"], "Probation Extended", f"Probation extended until {documents.nice(r['new_end'])}")
        letter, on = "Probation Extension Letter", r["new_end"]
    else:
        return "Approved. The decision about this employment stays with management; nothing was changed."
    if documents.ready(x.c, letter):
        try:
            documents.create(x, e, letter, on)
            return f"Approved. The {letter} is drafted and waits for its own approval."
        except Refuse:
            pass
    return f"Approved. Generate the {letter} under Document Generation."


# ── what one person sees ────────────────────────────────────────────────────
def snap(x: Ctx, steps) -> dict:
    c, wide = x.c, x.can["verify"] or x.can["itTasks"] or x.can["finTasks"]
    todo: dict = {}
    for r in c.execute(select(check_item).order_by(check_item.c.sort, check_item.c.id)).mappings():
        todo.setdefault((r["kind"], r["rec"]), []).append(r)
    cases = []
    for r in c.execute(select(onb_case).order_by(onb_case.c.id.desc())).mappings():
        if wide or r["emp_id"] == x.id or r["mgr"] == x.id or "Department Head" in x.roles and r["dept"] == x.me["dept"]:
            cases.append(dict(r, items=[dict(id=i["id"], name=i["name"], owner=i["owner"], due=i["due"], rule=i["rule"], by=x.name(i["done_by"]) if i["done_by"] else "",
                                             at=i["done_at"][:10], can=r["status"] == "In Progress" and may_tick(x, i["owner"], r["emp_id"], r["dept"], r["mgr"]),
                                             own=owns(x, i["owner"], r["emp_id"], r["dept"], r["mgr"])) for i in todo.get(("ONB", r["id"]), [])]))
    ids = {o["id"] for o in cases}
    out = dict(onb=cases, sess=[dict(r) for r in c.execute(select(training).order_by(training.c.on.desc(), training.c.id.desc())).mappings()
                                if x.can["verify"] or r["by_id"] == x.id or r["emp_id"] in x.scope or r["case_id"] in ids],
               prob=[dict(r, by=x.name(r["by_id"]), **steps.of("probation", r["id"])) for r in c.execute(select(probation_review).order_by(probation_review.c.id.desc())).mappings()
                     if r["emp_id"] in x.scope and (r["emp_id"] != x.id or r["status"] == "Approved") and (set(x.letters) & set("DHM") or r["emp_id"] == x.id)],
               onbcfg=dict(sessions=SESSIONS, ver=VER_STATES, owners=OWNERS, outcomes=OUTCOMES))
    if x.can["verify"]:
        out["bgv"] = [dict(id=v["id"], case=v["case_id"], name=v["name"], status=v["status"], by=x.name(v["by_id"]) if v["by_id"] else "", at=v["at"][:10], note=v["note"], file=v["file"])
                      for v in c.execute(select(verification).order_by(verification.c.case_id, verification.c.sort)).mappings()]
    if x.can["workflow"] or x.can["tplView"]:
        out["checks"] = [dict(r) for r in c.execute(select(check_template).order_by(check_template.c.kind, check_template.c.sort, check_template.c.id)).mappings()]
    return out


def tasks(x: Ctx, s: dict, add) -> None:
    soon = clock.add_days(clock.today(), 7)
    for o in s["onb"]:
        mine = [i for i in o["items"] if i["own"] and not i["at"] and i["due"] <= soon and i["rule"] != "auto"] if o["status"] == "In Progress" else []
        if mine:
            i = min(mine, key=lambda i: i["due"])
            add(f"T-{o['id']}", "action", "Pending Onboarding Activity", f"{o['id']} · {o['name']} · {i['name']}" + (f" and {len(mine) - 1} more" if len(mine) > 1 else ""),
                clock.add_days(i["due"], -4), i["due"], "onb-join" if set(x.letters) & set("DHFMS") else "ws-req", {"open": o["id"]})
        left = [v for v in s.get("bgv", []) if v["case"] == o["id"] and v["status"] in ("Pending", "In Progress")] if x.can["hire"] and o["status"] == "In Progress" else []
        if left:
            add(f"T-B{o['id']}", "action", "Pending Background Verification", f"{o['id']} · {o['name']} · {len(left)} check(s)", o["on"], clock.add_days(o["doj"], -1), "onb-docs", {"open": o["id"]})
    for t in s["sess"]:
        if t["by_id"] == x.id and t["status"] == "Scheduled":
            add(f"T-{t['id']}", "action", "Training Session", f"{t['type']} · {t['who']}", t["on"], t["on"], ("onb-kt" if t["type"] == SESSIONS[-1] else "onb-ind")
                if set(x.letters) & set("DH") or t["type"] == SESSIONS[-1] and "M" in x.letters else "ws-iv", {"open": t["id"]})


flow.HOOK["probation"] = _prob_hook
ACTIONS = {"onb.tick": onb_tick, "onb.employee": onb_employee, "ver.save": ver_save, "sess.save": sess_save, "sess.done": sess_done, "prob.save": prob_save, "chk.save": chk_save}
