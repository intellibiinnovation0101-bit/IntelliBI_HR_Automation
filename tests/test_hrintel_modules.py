"""HRIntel: recruitment, onboarding, exits, payroll, documents and performance. Offline, like test_hrintel.py."""
import base64
import datetime as dt
import json

import pytest
from sqlalchemy import insert, select, update
from test_hrintel import H, WEEK, World, _clock, srv, w  # noqa: F401 — fixtures
from hrintel import clock, letters, modules, payroll, snapshot
from hrintel.access import Forbidden, Refuse
from hrintel.schema import (app_user, approval_step, attendance_day, candidate, check_item, criteria_set, doc_version, document, employee, employee_salary, evaluation, feedback, incentive,
                            incentive_rule, interview, notification, offer, onb_case, payroll_archive, payroll_run, pip, requisition, resignation, salary_structure, settlement, stored_file,
                            verification)

PDF = base64.b64encode(b"%PDF-1.4 test").decode()
JD = "Speaks with students and follows up."


def step(w, kind, rec=None):
    return next((s for s in w.get(select(approval_step).where(approval_step.c.kind == kind, approval_step.c.status == "Pending").order_by(approval_step.c.id.desc())) if rec in (None, s["rec"])), None)


def approve(w, kind, ok=True, **d):
    """Decides every open level and returns who decided."""
    who = []
    while s := step(w, kind):
        n = int(s["approver"][-4:])
        w.do(n, "ap.decide", id=s["id"], ok=ok, **d)
        who.append(n)
    return who


def col(w, table, name, i=None):
    r = w.get(select(table).order_by(table.c.id.desc()) if i is None else select(table).where(table.c.id == i))
    return r[0][name]


def snap(w, n):
    with w.engine.begin() as c:
        return snapshot.build(w.x(c, n))


def templates(w):
    with w.engine.begin() as c:
        c.execute(update(doc_version).values(status="Active"))


def month(w, ym="2026-11", skip=()):
    """A complete month for everybody, without shortfalls."""
    rows = [(str(b), f"{d} {t}") for b in range(1, 8) for d in clock.days(ym + "-01", clock.month_end(ym)) if (b, d) not in skip for t in ("10:00:00", "19:05:00")]
    w.punches(rows, clock.month_end(ym) + " 23:59:00")


def hire(w, doj="2026-12-28"):
    w.do(3, "req.save", dept="Ops", desig="Counsellor", n=1, prio="High", type="Full-Time", tjd="2027-01-10", jd=JD, ctc=300000)
    approve(w, "requisition")
    w.do(2, "cand.save", name="Asha <b>Rao</b>", phone="98765 43210", email="a@x.in", req="REQ-0001", src="Naukri")
    w.do(2, "cand.move", id="CND-0001", to="Shortlisted")
    w.do(2, "iv.save", cand="CND-0001", round="HR", by_id="IBI-0005", mode="In Person", on="2026-12-17", at="11:00")


OFFER = dict(cand="CND-0001", ctc=300000, doj="2026-12-28", mgr="IBI-0003", desig="Counsellor", dept="Ops", type="Full-Time", location="Pune", prob=6, notice=30)


# ── approvals ───────────────────────────────────────────────────────────────
def test_nobody_approves_their_own_request(w):
    w.do(2, "req.save", dept="Ops", desig="Clerk", n=1, prio="Low", type="Full-Time", tjd="2027-01-10", jd=JD, hm="IBI-0002")
    assert step(w, "requisition")["approver"] == "IBI-0001"      # no department head; the HR Head raised it
    with pytest.raises(Forbidden):
        w.do(2, "ap.decide", id=step(w, "requisition")["id"], ok=True)
    with pytest.raises(Refuse):                                 # a rejection needs a reason
        w.do(1, "ap.decide", id=step(w, "requisition")["id"], ok=False)
    w.do(1, "ap.decide", id=step(w, "requisition")["id"], ok=False, reason="No budget")
    assert col(w, requisition, "status") == "Rejected"


def test_changed_workflow_counts_for_new_requests(w):
    with pytest.raises(Forbidden):
        w.do(3, "wf.propose", kind="incentive", levels=[["HR Head", 1]], reason="Faster")
    with pytest.raises(Refuse):
        w.do(2, "wf.propose", kind="workflow", levels=[["HR Head", 1]], reason="Faster")
    w.do(2, "wf.propose", kind="requisition", levels=[["Director", 1]], reason="One level is enough")
    assert approve(w, "workflow") == [1]
    w.do(3, "req.save", dept="Ops", desig="Clerk", n=1, prio="Low", type="Full-Time", tjd="2027-01-10", jd=JD)
    assert approve(w, "requisition") == [1] and col(w, requisition, "status") == "Approved"


# ── recruitment to the first day ────────────────────────────────────────────
def test_from_requisition_to_employee(w):
    templates(w)
    hire(w)
    with pytest.raises(Refuse, match="same contact number"):
        w.do(2, "cand.save", name="Asha R", phone="+91 9876543210", email="", req="REQ-0001", src="Naukri")
    with pytest.raises(Forbidden):                               # only the interviewer gives the feedback
        w.do(4, "iv.feedback", id=col(w, interview, "id"), rating=4, rec="Select", fb="Good communication skills")
    clock.set_now(dt.datetime(2026, 12, 17, 12, 0))
    w.do(5, "iv.feedback", id=col(w, interview, "id"), rating=4, rec="Select", fb="Good communication skills")
    w.do(2, "cand.move", id="CND-0001", to="Selected")
    with pytest.raises(Refuse):                                  # above the approved budget without a note
        w.do(2, "offer.save", **dict(OFFER, ctc=400000))
    w.do(2, "offer.save", **OFFER)
    with pytest.raises(Refuse):
        w.do(2, "offer.step", id="OFR-0001", to="Sent For Signature")
    assert approve(w, "offer") == [1]
    for to in ("Sent For Signature", "Signed", "Accepted"):
        w.do(2, "offer.step", id="OFR-0001", to=to)
    case = col(w, onb_case, "id")
    assert len(w.get(select(check_item).where(check_item.c.kind == "ONB"))) > 5 and w.get(select(verification))
    with pytest.raises(Refuse):
        w.do(2, "onb.employee", id=case)                         # too early
    clock.set_now(dt.datetime(2026, 12, 26, 12, 0))
    w.do(2, "onb.employee", id=case, email="asha@x.in", bio="9")
    e = w.get(select(employee).where(employee.c.id == "IBI-0008"))[0]
    assert (e["status"], e["mgr"], e["bio"]) == ("Probation", "IBI-0003", "9")
    assert w.get(select(employee_salary.c.ctc).where(employee_salary.c.emp_id == "IBI-0008"))[0]["ctc"] == 300000
    assert snap(w, 2)["probEnds"]["IBI-0008"] == "2027-06-27"


def test_candidates_are_hidden_from_other_people(w):
    hire(w)
    assert snap(w, 3)["cands"] and not snap(w, 4).get("cands") and not snap(w, 7).get("cands")
    five = snap(w, 5)                                            # the interviewer sees the interview, not the salary
    assert five["ivs"] and all("ectc" not in c for c in five.get("cands", []))
    with pytest.raises(Forbidden):
        w.do(4, "cand.save", name="X Y", phone="9", email="", req="REQ-0001", src="Naukri")


def test_probation_extension(w):
    templates(w)
    with w.engine.begin() as c:
        c.execute(update(employee).where(employee.c.id == "IBI-0004").values(status="Probation", doj="2026-07-01"))
    with pytest.raises(Forbidden):
        w.do(5, "prob.save", emp="IBI-0004", outcome="Confirm", rating=4, note="Works very well")
    w.do(3, "prob.save", emp="IBI-0004", outcome="Extend Probation", rating=3, note="Needs more time", new_end="2027-02-28")
    assert snap(w, 3)["probEnds"]["IBI-0004"] == "2026-12-31"
    approve(w, "probation")
    assert snap(w, 3)["probEnds"]["IBI-0004"] == "2027-02-28" and w.get(select(document))[0]["type"] == "Probation Extension Letter"


# ── exit ────────────────────────────────────────────────────────────────────
def test_exit_and_settlement(w):
    templates(w)
    w.do(4, "res.save", plwd="2026-12-31", waiver=True, reason="Moving to another city")
    assert approve(w, "resignation") == [3, 2, 1]
    assert w.get(select(employee).where(employee.c.id == "IBI-0004"))[0]["lwd"] == "2026-12-31"
    rid = col(w, resignation, "id")
    w.do(7, "fnf.calc", res=rid)
    with pytest.raises(Refuse, match="last working date"):
        w.do(7, "fnf.submit", id=col(w, settlement, "id"))
    clock.set_now(dt.datetime(2027, 1, 2, 12, 0))
    month(w, "2026-12")
    w.do(7, "fnf.calc", res=rid)
    s = w.get(select(settlement))[0]
    lines = {n: a for n, a, _ in json.loads(s["lines"])}
    assert lines["Pending Salary"] == 27000 and lines["Leave Encashment"] == 5 * 900 and lines["Professional Tax"] == -200 and lines["Notice Period Recovery"] < 0
    assert s["total"] == sum(lines.values())
    with pytest.raises(Refuse, match="clearance"):
        w.do(7, "fnf.submit", id=s["id"])
    with w.engine.begin() as c:
        c.execute(update(check_item).where(check_item.c.kind == "EXIT", check_item.c.rule != "auto").values(done_by="IBI-0002", done_at="2027-01-01 10:00:00"))
    w.do(7, "fnf.submit", id=s["id"])
    assert approve(w, "settlement") == [1]
    w.do(7, "fnf.settle", id=s["id"], on="2027-01-02", ref="Bank 1")
    assert "Full & Final Statement" in {d["type"] for d in w.get(select(document))}
    with w.engine.connect() as c:                                # not paid again by the monthly payroll
        assert "IBI-0004" not in [r["e"] for r in payroll.compute(w.x(c, 7), "2026-12")]


# ── payroll ─────────────────────────────────────────────────────────────────
def test_split_adds_up():
    assert payroll.split(33333, modules.PARTS) == [["Basic", 16666], ["House Rent Allowance", 6667], ["Leave Travel Allowance", 1667], ["Consolidated Allowance", 8333]]
    assert payroll.fy_of("2027-03") == "FY 2026-27" and payroll.fy_of("2027-04") == "FY 2027-28"


def line(w, i="IBI-0004", ym="2026-11"):
    with w.engine.connect() as c:
        return next(r for r in payroll.compute(w.x(c, 7), ym) if r["e"] == i)


def test_salary_of_a_month(w):
    month(w, skip={(4, "2026-11-10"), (4, "2026-11-11")})
    r = line(w)
    assert (r["gross"], r["paid"], r["earned"], r["pt"], r["pf"], r["net"]) == (27000, 28, 25200, 200, 0, 25000)
    w.do(7, "pay.profile", emp="IBI-0004", pf=True, esic=True, pt=False, tds=500)
    r = line(w)
    assert (r["pf"], r["esic"], r["pt"], r["tds"]) == (3024, 0, 0, 500)                 # 24% of Basic; above the ESIC limit
    with w.engine.begin() as c:
        c.execute(insert(employee_salary).values(emp_id="IBI-0004", eff="2026-11-16", ctc=270 * 12 * 200, reason="Raise"))
    assert line(w)["gross"] == 40500                                                    # half the month at each salary
    with w.engine.begin() as c:
        c.execute(update(employee).where(employee.c.id == "IBI-0005").values(doj="2026-11-21"))
        c.execute(update(attendance_day).where(attendance_day.c.emp_id == "IBI-0005", attendance_day.c.d < "2026-11-21").values(st="Absent"))
    assert line(w, "IBI-0005")["paid"] == 10


def test_unpaid_and_half_day_leave(w):
    month(w, skip={(4, "2026-11-10"), (4, "2026-11-11")})
    w.do(4, "leave.apply", type="LWP", d1="2026-11-10", d2="2026-11-10", reason="Family")
    w.do(4, "leave.apply", type="EL", d1="2026-11-11", d2="2026-11-11", half=True, reason="Family")
    for i in ("LV-0001", "LV-0002"):
        w.do(3, "leave.decide", id=i, ok=True)
    assert (line(w)["lwp"], line(w)["paid"]) == (1, 28.5)                                # no punch in the other half


def run(w, upto=9, ym="2026-11"):
    w.do(7, "pay.start", ym=ym)
    for st in range(min(upto, 5)):
        w.do(7, "pay.step", ym=ym, **{"from": st}, reason="Checked")
    if upto > 5:
        approve(w, "payroll")
        for st in range(6, upto):
            w.do(7, "pay.step", ym=ym, **{"from": st}, reason="Checked")


def test_payroll_from_start_to_reopening(w):
    month(w)
    with pytest.raises(Refuse):
        w.do(7, "pay.start", ym="2026-12")                       # not over yet
    for n in (2, 3, 4, 6):
        with pytest.raises(Forbidden):
            w.do(n, "pay.start", ym="2026-11")
    run(w, 5)
    with pytest.raises(Refuse):
        w.do(7, "pay.step", ym="2026-11", **{"from": 5})
    with pytest.raises(Forbidden):
        w.do(7, "ap.decide", id=step(w, "payroll")["id"], ok=True)
    approve(w, "payroll")
    w.do(7, "pay.step", ym="2026-11", **{"from": 6})
    w.do(7, "pay.step", ym="2026-11", **{"from": 7})
    assert not [d for d in snap(w, 4)["docs"] if d["type"] == "Salary Slip"]             # generated, not published
    with w.engine.begin() as c:                                                          # a later change does not reach a locked month
        c.execute(update(employee_salary).where(employee_salary.c.emp_id == "IBI-0004").values(ctc=1))
    w.do(7, "pay.step", ym="2026-11", **{"from": 8})
    slips = [d for d in snap(w, 4)["docs"] if d["type"] == "Salary Slip"]
    assert len(slips) == 1 and slips[0]["e"] == "IBI-0004"
    with w.engine.connect() as c:
        assert next(r for r in payroll.lines(c, "2026-11") if r["e"] == "IBI-0004")["net"] == 26800
    with pytest.raises(Forbidden):
        w.do(7, "pay.reopen", ym="2026-11", reason="Correction")
    w.do(1, "pay.reopen", ym="2026-11", reason="Correction")
    r = w.get(select(payroll_run))[0]
    assert (r["stage"], r["ver"]) == (4, 2) and len(w.get(select(payroll_archive))) == 7


def test_payroll_blockers_and_entries(w):
    month(w, skip={(4, "2026-11-10")})
    w.do(4, "leave.apply", type="EL", d1="2026-11-10", d2="2026-11-10", reason="Family")
    w.do(7, "pay.start", ym="2026-11")
    w.do(7, "pay.step", ym="2026-11", **{"from": 0})
    with pytest.raises(Refuse) as e:
        w.do(7, "pay.step", ym="2026-11", **{"from": 1})
    assert e.value.field == "reason"
    w.do(3, "leave.decide", id="LV-0001", ok=True)
    w.do(7, "pay.step", ym="2026-11", **{"from": 1})
    w.do(7, "pay.adjust", ym="2026-11", emp="IBI-0004", kind="Loan Recovery", amount=1000, note="Salary advance")
    assert line(w)["net"] == 25800
    with pytest.raises(Refuse):
        w.do(7, "pay.adjust", ym="2026-11", emp="IBI-0007", kind="Arrears", amount=1000, note="For myself")
    f = base64.b64encode(b"Employee ID,Net Payable,Remark\nIBI-0004,25800,Same\n").decode()
    w.do(7, "pay.compare", ym="2026-11", file="sheet.csv", data=f)
    assert snap(w, 7)["pay"][0]["cmp"] == {"IBI-0004": [25800, "Same"]}


def test_incentive_keeps_the_system_value(w):
    with pytest.raises(Forbidden):
        w.do(2, "inc.save", emp="IBI-0004", rule="IR-0001", ym="2026-11", target=10, actual=10)
    w.do(7, "inc.save", emp="IBI-0004", rule="IR-0001", ym="2026-11", target=10, actual=10)
    assert col(w, incentive, "sys") == 15000
    with pytest.raises(Refuse):
        w.do(7, "inc.save", emp="IBI-0004", rule="IR-0001", ym="2026-11", target=10, actual=12)
    w.do(7, "inc.submit")
    with pytest.raises(Forbidden):
        w.do(7, "inc.adjust", id="INC-0001", amount=9000, reason="One admission was cancelled")
    w.do(1, "inc.adjust", id="INC-0001", amount=9000, reason="One admission was cancelled")
    approve(w, "incentive")
    month(w)
    run(w)
    r = w.get(select(incentive))[0]
    assert (r["sys"], r["adj"], r["paid"]) == (15000, 9000, "2026-11")
    s = snap(w, 4)
    assert {d["type"] for d in s["docs"]} >= {"Salary Slip", "Incentive Statement"} and "pay" not in s


def test_incentive_modes(w):
    with w.engine.connect() as c:
        rules, x, e = {r["id"]: dict(r) for r in c.execute(select(incentive_rule)).mappings()}, w.x(c, 7), {"id": "IBI-0004", "dept": "Ops", "desig": "X"}
        assert payroll.inc_amount(x, rules["IR-0002"], e, 10, 7, "2026-11-01")[0] == 7000
        assert payroll.inc_amount(x, dict(rules["IR-0003"], cap=5000), e, 100000, 300000, "2026-11-01")[0] == 5000
        assert payroll.inc_amount(x, rules["IR-0001"], e, 10, 5, "2026-11-01")[0] == 0


def test_salary_structure_is_versioned(w):
    with pytest.raises(Refuse):
        w.do(7, "str.propose", name="New", eff="2026-12-01", parts=[["Basic", 60], ["Other", 30]], reason="New split")
    w.do(7, "str.propose", name="New", eff="2026-12-01", parts=[["Basic", 60], ["Other", 40]], reason="New split")
    assert approve(w, "structure") == [1]
    assert [r["status"] for r in w.get(select(salary_structure).order_by(salary_structure.c.id))] == ["Replaced", "Active"]


# ── documents ───────────────────────────────────────────────────────────────
def test_letter_needs_an_approved_template_and_another_person(w):
    d = dict(type="Hike Letter", emp="IBI-0004", on="2027-01-04", details="Thank you for the good work")
    with pytest.raises(Refuse):
        w.do(2, "doc.generate", **d)
    tid = next(t["id"] for t in snap(w, 2)["tpl"] if t["name"] == "Hike Letter")
    with pytest.raises(Refuse, match="Nonsense"):
        w.do(2, "tpl.save", id=tid, text="Dear {{Nonsense}}, thank you for your work with us.", reason="Testing")
    w.do(2, "tpl.save", id=tid, text=letters.STANDARD["Hike Letter"], reason="Checked text")
    assert approve(w, "template") == [1]
    w.do(2, "doc.generate", **d)
    assert step(w, "document")["approver"] != "IBI-0002"
    assert not snap(w, 4)["docs"]
    approve(w, "document")
    w.do(2, "doc.step", id="DOC-0001", to="Published")
    assert [x["type"] for x in snap(w, 4)["docs"]] == ["Hike Letter"]


def test_files_and_pdfs_over_http(srv, w):  # noqa: F811
    templates(w)
    w.keys = srv.app.state.h.keys
    with pytest.raises(Refuse):
        w.do(4, "doc.upload", type="Investment Declaration", period="FY 2026-27", file=dict(name="x.pdf", data=base64.b64encode(b"MZ program").decode()))
    w.do(4, "doc.upload", type="Investment Declaration", period="FY 2026-27", file=dict(name="x.pdf", data=PDF))
    fid = w.get(select(stored_file))[0]["id"]
    assert b"%PDF" not in w.get(select(stored_file))[0]["data"]                          # encrypted
    assert srv("emp").get(f"/api/file/{fid}").content.startswith(b"%PDF") and srv("fin").get(f"/api/file/{fid}").status_code == 200
    assert {srv(n).get(f"/api/file/{fid}").status_code for n in ("other", "mgr", "root")} <= {403, 404} and srv().get(f"/api/file/{fid}").status_code == 401
    month(w)
    run(w)
    slip = next(d["id"] for d in snap(w, 4)["docs"] if d["type"] == "Salary Slip")
    r = srv("emp").get(f"/api/pdf/doc/{slip}")
    assert r.content.startswith(b"%PDF") and "attachment" in r.headers["content-disposition"]
    for n in ("other", "mgr", "root"):
        assert {srv(n).get(f"/api/{k}/doc/{slip}").status_code for k in ("pdf", "view")} <= {403, 404}


# ── performance ─────────────────────────────────────────────────────────────
def cycle(w):
    w.do(2, "cycle.open", name="Quarter 3", kind="Quarterly", d1="2026-10-01", d2="2026-12-31", due="2027-01-10")
    return next(r["id"] for r in w.get(select(evaluation)) if r["emp_id"] == "IBI-0004")


def test_evaluation_through_all_levels(w):
    rev = cycle(w)
    n = len(json.loads(w.get(select(evaluation).where(evaluation.c.id == rev))[0]["items"]))
    with pytest.raises(Forbidden):
        w.do(3, "ev.manager", id=rev, scores=[4] * n, note="Before the self-evaluation")
    with pytest.raises(Refuse):
        w.do(4, "ev.self", id=rev, scores=[6] * n, note="Out of the scale")
    w.do(4, "ev.self", id=rev, scores=[5] * n, note="A good quarter for me")
    w.do(3, "ev.manager", id=rev, scores=[4] * n, note="Good, some follow-ups late")
    mine = next(r for r in snap(w, 4)["revs"] if r["id"] == rev)
    assert "ms" not in mine and "mgr" not in mine                                        # not final yet
    assert not [r for r in snap(w, 5)["revs"] if r["id"] == rev]
    w.do(2, "ev.review", id=rev, ok=True)
    with pytest.raises(Refuse):
        w.do(1, "ev.review", id=rev, ok=True, scores=[3] * n)
    w.do(1, "ev.review", id=rev, ok=True, scores=[3] * n, note="Compared with the other teams")
    r = w.get(select(evaluation).where(evaluation.c.id == rev))[0]
    assert (r["score_self"], r["score_mgr"], r["score"], r["stage"]) == (5, 4, 3, 5) and json.loads(r["mgr"]) == [4] * n
    assert next(q for q in snap(w, 4)["revs"] if q["id"] == rev)["fs"] == 3


def test_attendance_point():
    from hrintel.performance import weighted
    items = [["Target Achievement", 50], ["Attendance and Punctuality", 50]]
    assert (weighted(items, [4, 4]), weighted(items, [4, 4], 1), weighted(items, [4, 1], 1)) == (4, 3.5, 2.5)


def test_performance_is_private(w):
    w.do(3, "fb.save", emp="IBI-0004", type="Performance Concern", text="Late with three follow-ups")
    w.do(3, "fb.save", emp="IBI-0004", type="Formal Warning", text="Repeated absence without notice")
    assert not snap(w, 4)["fb"] and not snap(w, 6)["fb"] and not snap(w, 7)["fb"]
    approve(w, "feedback")
    assert [f["type"] for f in snap(w, 4)["fb"]] == ["Formal Warning"]
    with pytest.raises(Forbidden):
        w.do(5, "fb.save", emp="IBI-0004", type="Appreciation", text="Well done, colleague")


PLAN = dict(emp="IBI-0004", start="2026-12-17", days=30, every=7, reason="Targets missed for two months", areas="Follow-up", expected="All follow-ups on time", plan="Weekly review with the manager",
            targets=[["Follow-ups", "95%", "70%"]])


def test_improvement_plan(w):
    templates(w)
    w.do(3, "pip.save", **PLAN)
    assert not snap(w, 4)["pip"]
    approve(w, "pip")
    pid = col(w, pip, "id")
    w.do(4, "pip.ack", id=pid)
    with pytest.raises(Forbidden):
        w.do(4, "pip.review", id=pid, prog=100, note="All is well with me")
    w.do(3, "pip.review", id=pid, prog=40, note="Better than last week", now=["80%"])
    w.do(3, "pip.outcome", id=pid, outcome="Extended", more=14, reason="Improving, not complete")
    assert snap(w, 4)["pip"][0]["outcome"] == ""                                         # a proposal is not shown
    approve(w, "pip_outcome")
    p = w.get(select(pip))[0]
    assert (p["status"], p["days"], p["prog"]) == ("Active", 44, 40)
    w.do(3, "pip.outcome", id=pid, outcome="Unsuccessful", reason="No further improvement")
    approve(w, "pip_outcome")
    assert w.get(select(pip))[0]["status"] == "Unsuccessful" and w.get(select(employee).where(employee.c.id == "IBI-0004"))[0]["status"] == "Active"


def test_criteria_are_versioned(w):
    w.do(2, "crit.propose", name="Sales", items=[["Targets", 60], ["Quality", 40]], reason="Sales focus")
    approve(w, "criteria")
    assert {r["status"] for r in w.get(select(criteria_set))} == {"Superseded", "Active"}
    rev = cycle(w)
    assert json.loads(col(w, evaluation, "items", rev)) == [["Targets", 60], ["Quality", 40]]


# ── management and configuration ────────────────────────────────────────────
def test_director_figures_only_for_the_director(w):
    assert "overdue" in snap(w, 1) and all("overdue" not in snap(w, n) for n in (2, 3, 4, 6, 7))


def test_quick_links(w):
    assert snap(w, 4)["ql"][0]["url"].startswith("https://")
    for bad in ("javascript:alert(1)", "http://x.in", "https://x"):
        with pytest.raises(Refuse):
            w.do(2, "ql.save", title="X", url=bad)
    with pytest.raises(Forbidden):
        w.do(4, "ql.save", title="X", url="https://x.in/")
    assert [q["title"] for q in snap(w, 4)["ql"]] == ["Candidate Registration Form", "Employee Onboarding Form"]
    w.do(2, "ql.step", id=1, to="toggle")
    w.do(2, "ql.step", id=2, to="toggle")
    assert not snap(w, 4)["ql"] and snap(w, 2)["ql"]


def test_notification_rule_switches_a_notice_off(w):
    from hrintel import notify
    w.do(2, "ntf.save", event="Late Arrival", active=False, cc_mgr=False, cc_hr=False)
    w.do(2, "ntf.save", event="Missing Punch-Out", active=True, cc_mgr=False, cc_hr=False)
    with w.engine.begin() as c:
        notify.scan(c, {})
    clock.set_now(dt.datetime(2026, 12, 18, 12, 0))
    w.punches([("4", "2026-12-16 11:00:00"), ("4", "2026-12-16 20:30:00"), ("4", "2026-12-17 10:00:00")], "2026-12-18 11:00:00")
    with w.engine.begin() as c:
        notify.scan(c, {})
    got = {n["event"]: n for n in w.get(select(notification)) if n["emp_id"] == "IBI-0004"}
    assert "Late Arrival" not in got and got["Missing Punch-Out"]["cc_addr"] == ""


def test_seeding_twice_changes_nothing(w):
    from hrintel.schema import md
    count = lambda: {t.name: len(w.get(select(t))) for t in md.sorted_tables}  # noqa: E731
    before = count()
    with w.engine.begin() as c:
        modules.seed_missing(c)
    assert count() == before
    assert w.get(select(app_user))
