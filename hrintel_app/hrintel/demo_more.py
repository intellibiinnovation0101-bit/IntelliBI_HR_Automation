"""
Sample data for recruitment, onboarding, exits, payroll, documents and performance. Fictional, like demo.py.
Every record goes through the same actions as in the application, on the day it would have happened.
"""
from __future__ import annotations

import base64
import datetime as dt
import json

from sqlalchemy import insert, select, update

from . import clock, letters, modules
from .access import Refuse
from .schema import (approval_step, candidate, check_item, doc_template, doc_version, document, employee, employee_salary, evaluation, incentive, interview, offer, onb_case, pip,
                     requisition, resignation, settlement, training, verification)

BASE = ["Sales Counsellor", "Sales – B2C"]


def fill(c, keys, cfg, who) -> None:  # noqa: C901 — one long story, told in order
    now, today = clock.now(), clock.today()

    def at(days: int) -> None:
        t = now - dt.timedelta(days=days)
        clock.set_now(t - dt.timedelta(days=1) if t.weekday() == 6 else t)

    def do(n: int, action: str, /, **d):
        return modules.ACTIONS[action](who(c, n, keys, cfg), d)

    def last(table) -> str:
        return c.execute(select(table.c.id).order_by(table.c.id.desc())).scalar()

    def decide(kind: str, rec: str, ok: bool = True, levels: int = 9, **d) -> None:
        for _ in range(levels):
            s = c.execute(select(approval_step).where(approval_step.c.kind == kind, approval_step.c.rec == rec, approval_step.c.status == "Pending")).mappings().first()
            if not s:
                return
            do(int(s["approver"][-4:]), "ap.decide", id=s["id"], ok=ok, **d)

    def ahead(days: int) -> str:
        d = clock.add_days(clock.today(), days)
        return d if clock.weekday(d) != 6 else clock.add_days(d, 1)

    # ── approved templates and past salary revisions ──
    at(200)
    for tid, name, mode in c.execute(select(doc_template.c.id, doc_template.c.name, doc_template.c.mode)).all():
        if mode == "letter":
            text = c.execute(select(doc_version.c.text).where(doc_version.c.tpl == tid)).scalar()
            c.execute(update(doc_version).where(doc_version.c.tpl == tid).values(at=clock.stamp()))
            do(2, "tpl.save", id=tid, text=text, reason="Checked against the existing letters")
            decide("template", str(last(doc_version)))
    april = f"{int(today[:4]) - (today[5:] < '05-01')}-04-01"
    for n in (2, 4, 6, 7, 11, 13, 14):
        ctc = c.execute(select(employee_salary.c.ctc).where(employee_salary.c.emp_id == f"IBI-{n:04d}")).scalar()
        c.execute(update(employee_salary).where(employee_salary.c.emp_id == f"IBI-{n:04d}").values(ctc=round(ctc * .9)))
        c.execute(insert(employee_salary).values(emp_id=f"IBI-{n:04d}", eff=april, ctc=ctc, reason="Annual revision", by_id="IBI-0002", at=clock.stamp()))
    for n in (1, 2, 4, 6, 11, 13, 16):
        do(4, "pay.profile", emp=f"IBI-{n:04d}", pf=True, pt=True, esic=False, tds=15000 if n == 1 else 0)

    # ── recruitment ──
    reqs = {}
    for key, days, by, dept, desig, n, exp, ctc, prio, done in (
            ("ops", 120, 13, "Operations", "Operations Coordinator", 1, "1–3 years", 420000, "Medium", "closed"), ("dm", 75, 2, "Digital Marketing", "Digital Marketing Executive", 1, "1–3 years", 420000, "High", "open"),
            ("sales", 29, 6, *BASE[::-1], 3, "1–4 years", 420000, "High", "open"), ("train", 24, 13, "Training", "Data Analytics Trainer", 1, "3–6 years", 780000, "Medium", "open"),
            ("seo", 6, 2, "Digital Marketing", "SEO Executive", 1, "2–4 years", 450000, "Medium", "level"), ("bde", 2, 11, "Business Development – B2B", "Business Development Executive", 1, "2–5 years", 540000, "Low", "")):
        at(days)
        do(by, "req.save", dept=dept, desig=desig, n=n, exp=exp, ctc=ctc, prio=prio, type="Full-Time", tjd=ahead(45), hm=f"IBI-{by:04d}", skills="Communication, follow-up, MS Excel",
           jd=f"{desig} for the {dept} team in Pune. Sample text for the preview.")
        reqs[key] = last(requisition)
        if done in ("closed", "open"):
            at(days - 1)
            decide("requisition", reqs[key])
        if done == "level":
            decide("requisition", reqs[key], levels=1)
    cands = {}
    for key, req, days, name, src, exp, ctc, np in (
            ("gauri", "dm", 60, "Gauri Naik", "LinkedIn", 2.5, 380000, "30 Days"), ("shruti", "dm", 70, "Shruti Phadke", "Naukri", 2, 360000, "Immediate"), ("omkar", "sales", 26, "Omkar Salunkhe", "Referral", 3, 380000, "15 Days"),
            ("sneha", "sales", 24, "Sneha Bhatt", "Naukri", 1.5, 340000, "30 Days"), ("rahul", "sales", 22, "Rahul Kamble", "Walk-In", 1, 320000, "Immediate"), ("tanvi", "sales", 20, "Tanvi Deshpande", "Registration Form", 2, 350000, "15 Days"),
            ("yash", "sales", 15, "Yash Chavan", "Naukri", 4, 410000, "60 Days"), ("isha", "sales", 9, "Isha Kulkarni", "LinkedIn", 1, 330000, "Immediate"), ("arjun", "train", 20, "Arjun Reddy", "LinkedIn", 5, 760000, "30 Days"),
            ("neha", "train", 18, "Neha Saxena", "Referral", 4, 720000, "45 Days"), ("farhan", "train", 12, "Farhan Ansari", "Naukri", 3.5, 700000, "30 Days"), ("komal", "sales", 4, "Komal Jagtap", "College", 0, 280000, "Immediate"),
            ("omkar2", "sales", 3, "Omkar S.", "Website", 3, 380000, "15 Days"), ("ajay", "dm", 65, "Ajay Wagh", "Consultant", 3, 480000, "60 Days")):
        at(days)
        i = len(cands) + 1
        email = "omkar.salunkhe@mail.example" if key == "omkar2" else name.lower().replace(" ", ".") + "@mail.example"
        do(3, "cand.save", name=name, req=reqs[req], src=src, phone=f"97XXX XX{100 + i}", email=email, texp=exp, rexp=max(0, exp - .5), cctc=round(ctc * .85, -3), ectc=ctc, np=np,
           company="Sample Company", cur_desig="Executive", dup_ok=key == "omkar2")
        cands[key] = last(candidate)

    def interview_(key, days, rnd, by, on, rating=0, rec="", fb="", hour=11):
        at(days)
        do(3, "iv.save", cand=cands[key], round=rnd, by_id=f"IBI-{by:04d}", mode="Google Meet" if by == 16 else "In Person", on=ahead(on), at=f"{hour}:00")
        iid = last(interview)
        if rating:
            at(max(0, days - on - 1))
            do(by, "iv.feedback", id=iid, rating=rating, rec=rec, fb=fb)

    for key in ("omkar", "sneha", "rahul", "arjun", "neha", "gauri", "shruti", "ajay"):
        at(12 if key not in ("gauri", "shruti", "ajay") else 55)
        do(3, "cand.move", id=cands[key], to="Shortlisted")
    at(8)
    do(3, "cand.move", id=cands["tanvi"], to="Screening")
    do(3, "cand.move", id=cands["yash"], to="Rejected", reason="Notice period is too long")
    interview_("shruti", 52, "Technical", 2, 2, 4, "Select", "Good knowledge of campaigns and reporting.")
    interview_("gauri", 45, "Managerial", 2, 2, 5, "Select", "Strong portfolio, clear communication.", 12)
    interview_("ajay", 50, "HR", 3, 1, 2, "Reject", "Expected salary is above the budget.")
    interview_("omkar", 10, "Managerial", 6, 2, 4, "Shortlist For Next Round", "Confident on calls; needs product training.")
    interview_("arjun", 9, "Technical", 16, 2, 4, "Select", "Explained the case study well.")
    interview_("neha", 3, "Technical", 16, 2, hour=15)
    interview_("sneha", 4, "Managerial", 6, 2, hour=12)
    interview_("rahul", 1, "HR", 3, 3, hour=16)
    at(44)
    do(3, "cand.move", id=cands["ajay"], to="Rejected", reason="Expected salary is above the budget")
    do(3, "cand.note", id=cands["sneha"], kind="WhatsApp", text="Registration form shared")

    def offer_(key, days, ctc, doj, steps=(), approve=True):
        at(days)
        do(3, "cand.move", id=cands[key], to="Selected")
        q = c.execute(select(requisition).where(requisition.c.id == c.execute(select(candidate.c.req).where(candidate.c.id == cands[key])).scalar())).mappings().one()
        do(2, "offer.save", cand=cands[key], ctc=ctc, doj=doj, mgr=q["hm"], desig=q["desig"], dept=q["dept"], type="Full-Time", location="Pune – Wakad", prob=6, notice=60, incentive="Not applicable")
        oid = last(offer)
        if approve:
            decide("offer", oid)
        for i, s in enumerate(steps):
            at(days - 2 - i * 2)
            do(2, "offer.step", id=oid, to=s)
        return oid

    path = ("Sent For Signature", "Signed", "Accepted")
    offer_("shruti", 40, 400000, clock.add_days(today, -5), path)
    first = last(onb_case)
    offer_("gauri", 20, 420000, clock.add_days(today, 12) if clock.weekday(clock.add_days(today, 12)) != 6 else clock.add_days(today, 13), path)
    offer_("arjun", 2, 760000, clock.add_days(today, 30), approve=False)
    at(5)
    do(2, "onb.employee", id=first, email="shruti@hrintel.example", bio="21")
    at(3)
    rows = c.execute(select(check_item).where(check_item.c.kind == "ONB", check_item.c.rec == first, check_item.c.done_at == "", check_item.c.rule == "").order_by(check_item.c.sort)).mappings().all()
    for r in rows[:4]:
        do(2, "onb.tick", id=r["id"], ok=True)
    for i, v in enumerate(c.execute(select(verification).order_by(verification.c.case_id, verification.c.sort)).mappings().all()):
        if i < 5 or i in (7, 8):
            do(3, "ver.save", id=v["id"], status="Verified" if i != 4 else "In Progress", note="")
    for kind, by, days, on in (("Company Induction", 2, 4, 1), ("Application Training", 14, 2, 4), ("Knowledge Transfer Session", 2, 2, 6)):
        at(days)
        do(3, "sess.save", type=kind, who=first, by_id=f"IBI-{by:04d}", on=ahead(on), at="11:00")
        if on == 1:
            at(1)
            do(by, "sess.done", id=last(training), reason="Attended; the policies were explained")
    at(0)
    do(13, "sess.save", type="Knowledge Transfer Session", who="IBI-0015", by_id="IBI-0014", on=ahead(3), at="15:00")

    # ── exits ──
    def resign(n, days, lwd, reason, levels=9):
        e = f"IBI-{n:04d}"
        c.execute(update(employee).where(employee.c.id == e).values(status="Active", lwd=""))
        at(days)
        do(n, "res.save", plwd=lwd, reason=reason, waiver=True)
        rid = last(resignation)
        at(days - 3)
        decide("resignation", rid, levels=levels)
        return rid

    gone = resign(19, 105, clock.add_days(today, -50), "Moving to another city")
    at(50)
    c.execute(update(check_item).where(check_item.c.rec == gone, check_item.c.rule != "auto").values(done_by="IBI-0002", done_at=clock.stamp()))
    at(46)
    do(5, "fnf.calc", res=gone)
    do(5, "fnf.submit", id=last(settlement))
    decide("settlement", last(settlement))
    at(40)
    do(4, "fnf.settle", id=last(settlement), on=clock.today(), ref="Sample bank reference")
    do(2, "exit.letters", id=gone)
    for r, in c.execute(select(document.c.id).where(document.c.emp_id == "IBI-0019", document.c.status == "Pending Approval")).all():
        decide("document", r)
        do(2, "doc.step", id=r, to="Published")
    do(2, "exit.close", id=gone)
    leaving = resign(15, 47, clock.add_days(today, 13), "Higher studies")
    at(0)
    do(5, "fnf.calc", res=leaving)
    at(4)
    do(12, "res.save", plwd=clock.add_days(today, 62), reason="Better opportunity")
    decide("resignation", last(resignation), levels=1)

    # ── incentives and payroll ──
    months = [clock.add_months(today[:7] + "-01", -i)[:7] for i in (5, 4, 3, 2, 1)]
    for k, m in enumerate(months):
        clock.set_now(dt.datetime.fromisoformat(clock.month_end(m) + " 18:00:00") + dt.timedelta(days=2))
        if clock.today() > today:
            clock.set_now(now)
        for n, rl, target, actual in ((6, "IR-0001", 40, 34 + k * 3), (7, "IR-0002", 10, 8 + k), (11, "IR-0003", 800000, 700000 + 60000 * k)) + (((12, "IR-0003", 400000, 360000), (8, "IR-0002", 8, 6)) if k == 4 else ()):
            do(5, "inc.save", emp=f"IBI-{n:04d}", rule=rl, ym=m, target=target, actual=actual, basis="Sample sales report")
            iid = last(incentive)
            if k == 4 and n in (6, 8):
                if n == 6:
                    do(5, "inc.submit", id=iid)
                continue
            do(5, "inc.submit", id=iid)
            if n == 7 and k in (2, 4):
                do(1, "inc.adjust", id=iid, amount=16000, reason="Closed two corporate batches outside the slab")
            decide("incentive", iid)
        do(5, "pay.start", ym=m)
        if k == 3:
            do(5, "pay.adjust", ym=m, emp="IBI-0013", kind="Reimbursement", amount=2450, note="Travel to the college event")
        for st in range(4 if k == 4 else 5):
            do(4, "pay.step", ym=m, **{"from": st}, reason="Checked with HR")
        if k < 4:
            decide("payroll", m)
            for st in (6, 7, 8):
                do(4, "pay.step", ym=m, **{"from": st}, reason="Checked")
            for kind in ("TDS", "PF", "ESIC", "PT") if k < 3 else ("TDS",):
                do(5, "pay.filed", k=f"{m}:{kind}", ok=True, reason="Sample challan")
    clock.set_now(now)

    # ── performance ──
    q = int(today[5:7]) - (int(today[5:7]) - 1) % 3
    q1 = f"{today[:4]}-{q:02d}-01"
    prev = clock.add_months(q1, -3)

    def label(d):
        y, m = int(d[:4]) - (d[5:7] < "04"), int(d[5:7])
        return f"Q{(m - 4) % 12 // 3 + 1} FY {y}-{(y + 1) % 100:02d}"

    mood = {6: 4.3, 7: 4.4, 8: 3.4, 10: 2.6, 11: 4.1, 12: 3.6, 13: 4.5, 14: 3.8, 16: 4.2, 3: 3.7, 5: 3.6, 2: 4.2, 4: 4.3, 18: 3.5, 15: 3.3}

    def cycle(name, kind, d1, d2, when, due):
        clock.set_now(min(now, dt.datetime.fromisoformat(when + " 11:00:00")))
        do(2, "cycle.open", name=name, kind=kind, d1=d1, d2=d2, due=max(due, clock.today()))
        cid = c.execute(select(modules.performance.review_cycle.c.id).where(modules.performance.review_cycle.c.name == name)).scalar()
        return [dict(r) for r in c.execute(select(evaluation).where(evaluation.c.cycle == cid)).mappings()], cid

    def score(n, i, plus=0.0):
        s = mood.get(n, 3.6) + (0.2, -0.1, 0, 0.1, -0.2, 0.1, 0, -0.1)[i % 8] + plus
        return round(max(1, min(5, s)) * 2) / 2

    def carry(r, upto=5):
        n = int(r["emp_id"][-4:])
        if n == 21:                                      # joined a few days ago
            return
        k = len(json.loads(r["items"]))
        do(n, "ev.self", id=r["id"], scores=[score(n, i, .3) for i in range(k)], note="Sample self-evaluation comments")
        for _ in range(4):
            v = c.execute(select(evaluation).where(evaluation.c.id == r["id"])).mappings().one()
            if v["stage"] >= upto or not v["owner"]:
                return
            by = int(v["owner"][-4:])
            if v["stage"] == 1:
                do(by, "ev.manager", id=r["id"], scores=[score(n, i) for i in range(k)], note="Sample manager comments on the period")
            else:
                do(by, "ev.review", id=r["id"], ok=True, note="")

    for name, kind, d1, d2 in (("Annual " + f"FY {int(april[:4]) - 1}-{int(april[2:4]):02d}", "Annual", clock.add_months(april, -12), clock.add_days(april, -1)),
                               (label(prev), "Quarterly", prev, clock.add_days(q1, -1))):
        revs, cid = cycle(name, kind, d1, d2, clock.add_days(d2, 12), clock.add_days(d2, 30))
        for r in revs:
            carry(r)
        do(2, "cycle.close", id=cid, reason="Period completed")
    revs, _ = cycle(label(q1), "Quarterly", q1, clock.add_days(clock.add_months(q1, 3), -1), clock.add_days(today, -8), clock.add_days(max(today, clock.add_days(clock.add_months(q1, 3), -1)), 10))
    for r in revs:
        n = int(r["emp_id"][-4:])
        if n in (7, 8, 10, 14, 16, 3, 11):
            carry(r, 1 if n in (8, 10) else 3 if n in (3, 11) else 2)
    for days, n, kind, by, text in ((40, 10, "Performance Concern", 6, "Conversion is below the target for the second month. We agreed on closer coaching."),
                                    (27, 10, "Coaching Session", 7, "Shadowed six counselling calls; practised objection handling."), (16, 7, "Appreciation", 1, "Closed two corporate batches this month."),
                                    (22, 8, "Positive Feedback", 6, "Consistent follow-up on open leads."), (2, 8, "Improvement Feedback", 6, "Please plan the day so that the nine hours are complete."),
                                    (18, 14, "Positive Feedback", 13, "Batch allocation completed ahead of schedule.")):
        at(days)
        if by == 7:
            by, text = 6, text + " Together with Pooja Bhosale."
        do(by, "fb.save", emp=f"IBI-{n:04d}", type=kind, text=text)
    at(35)
    do(6, "pip.save", emp="IBI-0010", start=clock.today(), days=60, every=7, reason="Conversion below 60% of the target for two months and repeated attendance violations.",
       areas="Lead follow-up, objection handling, punctuality", expected="At least 80% of the monthly target; at most two attendance violations per month.",
       targets=[["Admissions per month", "8 of 10", "4 of 10"], ["Follow-ups on the due date", "95%", "78%"], ["Attendance violations per month", "2 or fewer", "7"]],
       plan="Weekly call shadowing with the Senior Counsellor; daily follow-up review at 18:30.")
    decide("pip", last(pip))
    do(10, "pip.ack", id=last(pip))
    for i, days in enumerate((27, 20, 13)):
        at(days)
        do(6, "pip.review", id=last(pip), prog=15 + i * 15, note="Follow-ups are improving; objection handling needs more practice.", now=[f"{4 + i} of 10", f"{80 + i * 3}%", str(6 - i)])

    # ── probation, letters and papers ──
    at(1)
    do(6, "prob.save", emp="IBI-0009", outcome="Confirm", rating=4, note="Meets the expectations of the role.")
    do(3, "doc.generate", type="Appointment Letter", emp="IBI-0017", on=clock.today())
    do(2, "doc.generate", type="Hike Letter", emp="IBI-0008", on=ahead(20), details="Thank you for the steady improvement.")
    pdf = base64.b64encode(letters.pdf("Sample Company", [{"k": "p", "t": "Sample file. Not a government document."}])).decode()
    for n in (7, 8, 13):
        do(5, "doc.upload", type="Form 16", emp=f"IBI-{n:04d}", period=f"FY {int(april[:4]) - 1}-{april[2:4]}", file=dict(name="sample.pdf", data=pdf))
    do(8, "doc.upload", type="Investment Declaration", period=f"FY {april[:4]}-{int(april[2:4]) + 1:02d}", file=dict(name="declaration.pdf", data=pdf))
    at(0)
    try:
        do(2, "str.propose", name="Standard Structure", eff=clock.add_months(today, 1)[:7] + "-01", parts=modules.PARTS, reason="As in the existing offer letters")
    except Refuse:
        pass
    clock.set_now(now)
