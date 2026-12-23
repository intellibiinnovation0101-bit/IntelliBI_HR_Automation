"""
Sample-data mode (Start_HRIntel.bat demo). Every person, amount and punch here is fictional, from the approved
prototype. It uses its own database in temp/, rebuilt on every start, and never opens the real one.
"""
from __future__ import annotations

import datetime as dt
import random

from sqlalchemy import insert, select, update

from . import clock, demo_more, flow, importer, notify, service
from .access import Ctx, Refuse
from .attendance import holidays, process, put_setting
from .schema import app_user, employee, employee_history, employee_salary, holiday, holiday_cal, leave_app, regularization

PERSONAS = {"D": ("Director", "IBI-0001"), "H": ("HR Head", "IBI-0002"), "F": ("Finance Head", "IBI-0004"), "M": ("Reporting Manager", "IBI-0006"),
            "E": ("Employee", "IBI-0008"), "S": ("Super Admin", "IBI-0018")}
# id, name, department, designation, manager, joining date (or days before today), type, status, annual CTC, chance of an irregular day
PEOPLE = [
    (1, "Aditi Kulkarni", "Management", "Director", 0, "2019-04-01", "Full-Time", "Active", 2400000, .02),
    (2, "Sameer Deshmukh", "Human Resources", "HR Head", 1, "2021-06-14", "Full-Time", "Active", 960000, .05),
    (3, "Meera Joshi", "Human Resources", "HR Executive", 2, "2025-02-03", "Full-Time", "Active", 420000, .08),
    (4, "Sanjay Patil", "Finance & Administration", "Finance Head", 1, "2022-01-10", "Full-Time", "Active", 1080000, .04),
    (5, "Kavita Shinde", "Finance & Administration", "Finance Executive", 4, "2025-03-17", "Full-Time", "Active", 480000, .10),
    (6, "Vikram Nair", "Sales – B2C", "Sales Manager", 1, "2023-08-01", "Full-Time", "Active", 900000, .06),
    (7, "Pooja Bhosale", "Sales – B2C", "Senior Sales Counsellor", 6, "2024-01-22", "Full-Time", "Active", 600000, .10),
    (8, "Imran Shaikh", "Sales – B2C", "Sales Counsellor", 6, "2025-04-07", "Full-Time", "Active", 420000, .18),
    (9, "Nandini Gokhale", "Sales – B2C", "Sales Counsellor", 6, 165, "Full-Time", "Probation", 360000, .12),
    (10, "Amit Pawar", "Sales – B2C", "Sales Counsellor", 6, "2025-02-17", "Full-Time", "Active", 360000, .42),
    (11, "Shalini Kale", "Business Development – B2B", "BDE Manager", 1, "2023-11-20", "Full-Time", "Active", 840000, .05),
    (12, "Rohit Jadhav", "Business Development – B2B", "Business Development Executive", 11, "2025-05-12", "Full-Time", "Active", 480000, .15),
    (13, "Priya Menon", "Operations", "Operations Manager", 1, "2022-09-05", "Full-Time", "Active", 840000, .04),
    (14, "Tushar More", "Operations", "Operations Coordinator", 13, "2024-01-08", "Full-Time", "Active", 390000, .12),
    (15, "Anjali Rao", "Operations", "Operations Coordinator", 13, "2025-03-03", "Full-Time", "Notice Period", 390000, .10),
    (16, "Karan Mehta", "Training", "Technical Trainer", 13, "2025-06-02", "Full-Time", "Active", 720000, .08),
    (17, "Divya Iyer", "Digital Marketing", "Digital Marketing Executive", 2, 40, "Full-Time", "Probation", 400000, .10),
    (18, "Mahesh Gaikwad", "Finance & Administration", "Admin Executive", 4, "2025-07-14", "Full-Time", "Active", 300000, .07),
    (19, "Nikhil Sawant", "Sales – B2C", "Sales Counsellor", 6, "2025-01-13", "Full-Time", "Relieved", 360000, .1),
    (20, "Ritu Agarwal", "Operations", "Intern – Operations", 13, 75, "Intern", "Active", 180000, .10)]
ROLE = {1: "Director", 2: "HR Head", 3: "HR Executive", 4: "Finance Head", 5: "Finance Executive", 6: "Department Head", 11: "Department Head",
        13: "Department Head", 16: "Interviewer", 18: "Super Admin"}


def _id(n: int) -> str:
    return f"IBI-{n:04d}" if n else ""


def freeze() -> None:
    """The evening of the last finished working day, so the sample dashboards always show a full day."""
    now = dt.datetime.now()
    d = now.date() if now.hour >= 22 else now.date() - dt.timedelta(days=1)
    while d.weekday() == 6:
        d -= dt.timedelta(days=1)
    clock.set_now(dt.datetime.combine(d, dt.time(21, 30)))


def _as(c, n: int, keys, cfg) -> Ctx:
    u = c.execute(select(app_user).where(app_user.c.emp_id == _id(n))).mappings().one()
    e = c.execute(select(employee).where(employee.c.id == _id(n))).mappings().one()
    return Ctx(c, dict(e), u["roles"].split(","), keys, cfg)


def _roster(c, keys, cfg: dict, today: str) -> None:
    """Sales – B2C works a weekly roster from next Monday: Early, General and Late, one weekly off each, Sundays worked."""
    from . import roster
    from .schema import shift, shift_alloc
    hr, d = _as(c, 2, keys, cfg), _as(c, 1, keys, cfg)
    for code, name, a, b in (("ES", "Early Shift", "09:00", "18:00"), ("LS", "Late Shift", "12:00", "21:00")):
        service.shift_propose(hr, dict(code=code, name=name, start=a, end=b, off=[6], brk=0, eff=today, reason="Sales – B2C counselling hours"))
        service.shift_decide(d, dict(id=c.execute(select(shift.c.id).where(shift.c.code == code)).scalar(), ok=True))
    ws = clock.add_days(today, 7 - clock.weekday(today))
    c.execute(insert(shift_alloc).values(level="Department", target="Sales – B2C", code="GEN", eff=ws, timing="Flexible", off_mode="Flexible", off_days="6",
                                         by_id="IBI-0002", at=clock.stamp()))
    week1 = {"IBI-0006": "GEN GEN GEN GEN GEN GEN OFF", "IBI-0007": "ES ES ES OFF ES ES ES", "IBI-0008": "LS LS OFF LS LS LS LS",
             "IBI-0009": "GEN GEN GEN GEN OFF LS LS", "IBI-0010": "OFF LS LS LS LS LS GEN"}
    week2 = {"IBI-0007": "OFF GEN GEN GEN GEN GEN GEN", "IBI-0008": "ES ES ES OFF ES ES ES", "IBI-0009": "GEN OFF GEN GEN GEN GEN LS",
             "IBI-0010": "LS LS OFF LS LS LS GEN"}
    roster.save(d, dict(ws=ws, days={k: v.split() for k, v in week1.items()}))
    roster.save(_as(c, 6, keys, cfg), dict(ws=clock.add_days(ws, 7), days={k: v.split() for k, v in week2.items()}))


def _concessions(c, today: str) -> None:
    """Operations may leave 30 minutes early twice a week and arrive 30 minutes late once a week, from two weeks ago."""
    from .schema import shift_alloc
    c.execute(insert(shift_alloc).values(level="Department", target="Operations", code="GEN", eff=clock.add_days(today, -14 - clock.weekday(today)), timing="Fixed", off_mode="Shift",
                                         off_days="", early_min=30, early_n=2, late_min=30, late_n=1, by_id="IBI-0002", at=clock.stamp()))


def _comp_off(c, keys, cfg: dict, first: str) -> None:
    """Requests of a worked holiday. In the sample company the rules count from its first month, not from January 2027."""
    from . import compoff
    from .schema import approval_step, comp_off, rule_version
    c.execute(update(rule_version).where(rule_version.c.rule_id.like("R-CMP-%")).values(eff=first))
    put_setting(c, "compoff_from", first)
    compoff.scan(c, cfg)
    for k, r in enumerate(c.execute(select(comp_off).order_by(comp_off.c.id)).mappings().all()):
        s = c.execute(select(approval_step).where(approval_step.c.kind == "compoff", approval_step.c.rec == r["id"], approval_step.c.status == "Pending")).mappings().first()
        if k % 2 == 0 and s:
            flow.decide(_as(c, int(s["approver"][-4:]), keys, cfg), dict(id=s["id"], ok=True, reason=""))


def build(c, keys, cfg: dict) -> None:
    rnd, today = random.Random(7), clock.today()
    year, first = int(today[:4]), clock.add_months(today, -2)[:7] + "-01"
    for n, name, dept, desig, mgr, doj, typ, st, ctc, _ in PEOPLE:
        eid, mail = _id(n), name.split()[0].lower() + "@hrintel.example"
        doj = doj if isinstance(doj, str) else clock.add_days(today, -doj)
        lwd = clock.add_days(today, 12) if st == "Notice Period" else clock.add_days(today, -50) if st == "Relieved" else ""
        c.execute(insert(employee).values(
            id=eid, name=name, dept=dept, desig=desig, mgr=_id(mgr), branch="Pune – Wakad", doj=doj, type=typ, status=st, bio=str(n), email=mail,
            personal_email=name.lower().replace(" ", ".") + "@mail.example", phone=f"98XXX XX{10 + n * 3:03d}", lwd=lwd, created_at=first + " 09:00:00",
            dob=f"{1986 + n * 7 % 13}-{1 + n * 5 % 12:02d}-{3 + n * 11 % 25:02d}", emg_name="Sample Contact", emg_rel="Parent", emg_phone="99XXX XX000"))
        c.execute(insert(employee_history).values(emp_id=eid, eff=doj, kind="Joined", detail=f"Joined as {desig} in {dept}", by_id="IBI-0002", at=clock.stamp()))
        c.execute(insert(employee_salary).values(emp_id=eid, eff=doj, ctc=ctc, reason="Joining salary", by_id="IBI-0002", at=clock.stamp()))
        c.execute(insert(app_user).values(emp_id=eid, email=mail, roles=ROLE.get(n, ""), active=st != "Relieved", valid_from=0))
        if typ != "Intern":
            service.ledger_add(c, eid, max(f"{year}-01-01", doj), "Opening", n % 4 + 3, "Opening balance", f"OPEN:{eid}")
    for y in (year, year + 1):
        c.execute(update(holiday_cal).where(holiday_cal.c.year == y).values(stage=3 if y == year else 0, by_id="IBI-0002", appr_id="IBI-0001"))
    c.execute(holiday.delete().where(holiday.c.year == year, holiday.c.d == ""))
    c.execute(insert(holiday).values(year=year, name="Christmas", d=f"{year}-12-25", type="Festival", mand="Mandatory"))
    service.accrue(c)

    # requests go through the same services as in the application
    def leave(n, off, length, why, typ="EL", decide=None, half=False):
        x = _as(c, n, keys, cfg)
        a = clock.add_days(today, off)
        for shift in range(8):
            d1 = clock.add_days(a, shift)
            try:
                service.leave_apply(x, dict(type=typ, d1=d1, d2=clock.add_days(d1, length - 1), reason=why, half=half))
                break
            except Refuse:
                continue
        else:
            return
        r = c.execute(select(leave_app).where(leave_app.c.emp_id == x.id).order_by(leave_app.c.id.desc())).mappings().first()
        c.execute(update(leave_app).where(leave_app.c.id == r["id"]).values(on=min(clock.add_days(a, -5), clock.add_days(today, -1))))
        if decide is not None:
            service.leave_decide(_as(c, int(r["approver"][-4:]), keys, cfg), dict(id=r["id"], ok=decide, reason="" if decide else "Month-end closing"))

    leave(12, -42, 1, "Personal work", decide=False)
    leave(7, -32, 2, "Family function", decide=True)
    leave(14, -25, 1, "Fever", decide=True)
    leave(18, -21, 1, "Personal work", "LWP", True)
    leave(12, -15, 2, "Travel", decide=True)
    leave(16, -9, 1, "Personal work", decide=True, half=True)
    leave(5, 0, 2, "Family function", decide=True)
    leave(3, 9, 3, "Family function", decide=True)
    leave(8, 5, 2, "Home town visit")
    leave(10, 2, 2, "Personal work")
    leave(14, 8, 3, "Family travel")

    H, rows, log, away = holidays(c), [], 0, set()
    for r in c.execute(select(leave_app).where(leave_app.c.status == "Approved", leave_app.c.half.is_(False))).mappings():
        away |= {(r["emp_id"], d) for d in clock.days(r["d1"], r["d2"])}
    for n, *_x, chance in PEOPLE:
        e = c.execute(select(employee).where(employee.c.id == _id(n))).mappings().one()
        for d in clock.days(max(first, e["doj"]), min(today, e["lwd"] or today)):
            if clock.weekday(d) == 6 or d in H or (e["id"], d) in away:
                continue
            i, o, k = 600 - rnd.randint(-6, 14), 1140 + rnd.randint(2, 30), rnd.random()
            if k < chance:
                kind = rnd.choice(["late", "late", "short", "short", "early", "absent", "in", "out"])
                i = 600 + rnd.randint(14, 75) if kind == "late" else 605 if kind == "short" else i
                o = 1140 - rnd.randint(1, 9) if kind == "short" else 1140 - rnd.randint(20, 150) if kind == "early" else o
                i, o = (None, None) if kind == "absent" else (None if kind == "in" else i, None if kind == "out" else o)
            for m in (i, rnd.randint(790, 830) if rnd.random() < .2 and i and o else None, o):
                if m is not None:
                    log += 1
                    rows.append({"DeviceLogId": log, "UserId": str(n), "DeviceId": "1", "LogDate": f"{d} {m // 60:02d}:{m % 60:02d}:00", "_Source Table": "Sample"})
    fest = max((d for d in H if first <= d < today), default="")
    worked = [n for n, *_x in PEOPLE if n in (7, 8, 12, 14, 16)] if fest else []
    for k, n in enumerate(worked):                          # they worked on the last holiday; one of them for half a day
        rows += [{"DeviceLogId": 9100 + 2 * k + j, "UserId": str(n), "DeviceId": "1", "LogDate": f"{fest} {t}:00", "_Source Table": "Sample"} for j, t in enumerate(("10:02", "15:10" if k == 1 else "19:06"))]
    rows += [{"DeviceLogId": 9000 + i, "UserId": "41", "DeviceId": "1", "LogDate": f"{clock.add_days(today, -i)} 10:0{i}:00"} for i in range(3)]
    importer.store(c, rows, "Sample Data", clock.stamp())

    from .schema import attendance_day as ad
    miss = c.execute(select(ad).where(ad.c.st.like("Missing%"), ad.c.d < today, ad.c.emp_id != "IBI-0001").order_by(ad.c.d.desc()).limit(6)).mappings().all()
    for k, r in enumerate(miss):
        gap = "Missing Punch-In" if r["in_m"] is None else "Missing Punch-Out"
        x = _as(c, int(r["emp_id"][-4:]), keys, cfg)
        service.reg_create(x, dict(d=r["d"], kind=gap, req_in="10:02" if r["in_m"] is None else "", req_out="" if r["in_m"] is None else "19:06",
                                   reason="The device did not read my finger"))
        g = c.execute(select(regularization).where(regularization.c.emp_id == x.id, regularization.c.d == r["d"])).mappings().first()
        if k >= 3:
            service.reg_decide(_as(c, int(g["approver"][-4:]), keys, cfg), dict(id=g["id"], ok=k != 4, reason="No one saw the employee at work" if k == 4 else ""))
    hr = _as(c, 2, keys, cfg)
    service.rule_propose(hr, dict(id="R-ATT-001", num=15, eff=clock.add_months(today, 1)[:7] + "-01", reason="Traffic at the Wakad junction"))
    service.sensitive_save(hr, dict(id="IBI-0008", pan="ABCDE1234F", uan="100000004321", bank_name="Sample Bank", bank_account="123456784321", ifsc="SMPL0000123"))
    demo_more.fill(c, keys, cfg, _as)
    _roster(c, keys, cfg, today)
    _concessions(c, today)
    process(c)
    _comp_off(c, keys, cfg, first)
    put_setting(c, "notices_from", clock.add_days(today, -6))
    notify.scan(c, cfg)
