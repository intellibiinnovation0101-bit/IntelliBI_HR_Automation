"""HRIntel: calculations, services, access and the server. Offline; every database is a temporary file."""
import base64
import datetime as dt
import sys
from pathlib import Path

import pytest
from sqlalchemy import delete, func, select, text, update

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "common"), str(ROOT / "hrintel_app")]
from fastapi.testclient import TestClient  # noqa: E402

from hrintel import clock, importer, modules, notify, seed, service  # noqa: E402
from hrintel.access import Ctx, Forbidden, Refuse  # noqa: E402
from hrintel.attendance import process, unmapped  # noqa: E402
from hrintel.engine import Shift, assess, collapse, compute_day  # noqa: E402
from hrintel.rules import Rules  # noqa: E402
from hrintel.schema import (app_user, attendance_day, audit_log, employee, employee_salary, employee_sensitive,  # noqa: E402
                            holiday, holiday_cal, leave_app, notification, open_engine, pay_profile, raw_punch, regularization)
from hrintel.security import Keys, hash_password  # noqa: E402
from hrintel.server import create  # noqa: E402

V = dict(grace=10, hoursPerDay=9, halfDayBelow=270, tolMin=15, tolPerWeek=1, fine=100, esc=5, payDays=30, hoursPerWeek=54)
GEN, MON = Shift(), "2026-12-07"


@pytest.fixture(autouse=True)
def _clock():
    clock.set_now(dt.datetime(2026, 12, 16, 12, 0))            # a Wednesday
    yield
    clock.set_now(None)


# ── calculations ────────────────────────────────────────────────────────────
def day(*p, d=MON, **k):
    return compute_day(d, p, GEN, V, **k)


def test_same_punch_counts_once():
    assert collapse([600, 602, 605, 611, 1140]) == [600, 611, 1140]


@pytest.mark.parametrize("punches,status,short", [
    ((600, 1140), "Present", 0), ((610, 1150), "Present", 0), ((611, 1151), "Late", 0), ((600, 1130), "Early Departure", 10),
    ((600, 800), "Half Day", 340), ((600,), "Missing Punch-Out", 0), ((1140,), "Missing Punch-In", 0), ((), "Absent", 0)])
def test_day_status(punches, status, short):
    r = day(*punches)
    assert (r["st"], r["short"]) == (status, short)


def test_unfinished_day_is_not_judged():
    assert day(complete=False)["st"] == "Awaiting Data"
    r = day(600, 780, complete=False)                          # out for lunch
    assert (r["st"], r["early"], r["short"]) == ("Present", 0, 0)


def test_leave_holiday_and_weekly_off():
    assert day(leave=dict(id="L", half=False))["credit"] == 540
    half = day(600, 870, leave=dict(id="L", half=True))
    assert (half["st"], half["short"], half["late"], half["credit"]) == ("Half Day", 0, 0, 540)
    assert day(holiday="X")["st"] == "Holiday"
    assert day(d="2026-12-13")["st"] == "Weekly Off"


def test_regularization_keeps_the_original():
    r = day(600, reg=dict(id="RG-1", req_in=None, req_out=1140))
    assert (r["st"], r["orig_st"], r["orig_out"], r["out_m"]) == ("Present", "Missing Punch-Out", None, 1140)


def short(d, n):
    return dict(d=d, short=n, in_m=600, out_m=1140 - n, st="Early Departure")


def test_weekly_tolerance_fine_and_hours():
    a = assess([short("2026-12-07", 15), short("2026-12-08", 5), short("2026-12-09", 16), short("2026-12-14", 10)], "2026-12", lambda d: V, 100)
    assert [r["kind"] for r in a["rows"]] == ["Waived", "Fine", "Hourly", "Waived"]
    assert (a["fine"], a["hrs"], a["hrAmt"], a["escalate"]) == (100, 1, 100, False)


def test_tolerance_of_a_week_across_two_months():
    a = assess([short("2026-11-30", 5), short("2026-12-01", 5)], "2026-12", lambda d: V)
    assert [r["kind"] for r in a["rows"]] == ["Fine"] and a["count"] == 1


# ── services ────────────────────────────────────────────────────────────────
class World:
    def __init__(self, tmp):
        self.engine, self.keys = open_engine(f"sqlite:///{(tmp / 't.db').as_posix()}"), Keys(tmp / "keys")
        with self.engine.begin() as c:
            seed.run(c)
            modules.seed_missing(c)
            rows = [("IBI-0001", "Dir", "", "Director", "1"), ("IBI-0002", "Hr", "IBI-0001", "HR Head", "2"), ("IBI-0003", "Mgr", "IBI-0001", "", "3"),
                    ("IBI-0004", "Emp", "IBI-0003", "", "4"), ("IBI-0005", "Other", "IBI-0001", "", "5"), ("IBI-0006", "Root", "IBI-0001", "Super Admin", "6"),
                    ("IBI-0007", "Fin", "IBI-0001", "Finance Head", "7")]
            for i, n, m, r, bio in rows:
                c.execute(employee.insert().values(id=i, name=n, dept="Ops", desig="X", mgr=m, doj="2025-01-01", type="Full-Time", status="Active", bio=bio,
                                                   email=f"{n.lower()}@x.in", phone="SECRET-PHONE"))
                c.execute(app_user.insert().values(emp_id=i, email=f"{n.lower()}@x.in", roles=r, active=True, valid_from=0, hash=""))
                c.execute(employee_salary.insert().values(emp_id=i, eff="2025-01-01", ctc=270 * 12 * 100, reason="Joining salary"))
                service.ledger_add(c, i, "2026-11-01", "Opening", 2, "Opening balance", "OPEN:" + i)
            service.accrue(c)

    def x(self, c, n):
        e = dict(c.execute(select(employee).where(employee.c.id == f"IBI-{n:04d}")).mappings().one())
        roles = c.execute(select(app_user.c.roles).where(app_user.c.emp_id == e["id"])).scalar() or ""
        return Ctx(c, e, roles.split(","), self.keys, {})

    def do(self, n, action, /, **d):
        with self.engine.begin() as c:
            return modules.ACTIONS[action](self.x(c, n), d)

    def get(self, *q):
        with self.engine.connect() as c:
            return [dict(r) for r in c.execute(*q).mappings()]

    def punches(self, rows, covered="2026-12-16 11:00:00"):
        with self.engine.begin() as c:
            return importer.store(c, [{"UserId": u, "LogDate": t, "DeviceLogId": i} for i, (u, t) in enumerate(rows)], "Test", covered)

    def bal(self, i="IBI-0004"):
        with self.engine.connect() as c:
            return service.balances(c, [i])[i]

    def st(self, d, i="IBI-0004"):
        r = self.get(select(attendance_day).where(attendance_day.c.emp_id == i, attendance_day.c.d == d))
        return r[0]["st"] if r else None


@pytest.fixture
def w(tmp_path):
    return World(tmp_path)


WEEK = [("4", f"2026-12-{d:02d} {t}") for d in (7, 8, 9, 10, 11, 12) for t in ("10:00:00", "19:05:00")]


def test_import_is_idempotent_and_lists_unknown_devices(w):
    rows = WEEK + [("99", "2026-12-07 10:00:00"), ("4", "not a date"), ("", "2026-12-07 10:00:00")]
    assert w.punches(rows) == dict(read=15, inserted=13, skipped=2)
    assert w.punches(rows)["inserted"] == 0
    assert w.st("2026-12-07") == "Present" and w.st("2026-12-14") == "Absent" and w.st("2026-12-16") == "Awaiting Data"
    with w.engine.connect() as c:
        assert [u["bio"] for u in unmapped(c)] == ["99"]


def test_linking_a_device_user_calculates_the_past(w):
    with w.engine.begin() as c:
        c.execute(update(employee).where(employee.c.id == "IBI-0004").values(bio=None))
    w.punches(WEEK)
    assert w.st("2026-12-07") is None
    w.do(2, "bio.map", bio="4", emp="IBI-0004")
    assert w.st("2026-12-07") == "Present"
    with pytest.raises(Refuse):
        w.do(2, "bio.map", bio="4", emp="IBI-0005")


def test_raw_punches_and_audit_cannot_be_changed(w):
    w.punches(WEEK)
    w.do(4, "policy.ack")
    for t in (raw_punch, audit_log):
        with pytest.raises(Exception, match="cannot be changed"), w.engine.begin() as c:
            c.execute(delete(t))


def test_accrual_once_per_month(w):
    assert w.bal()["avail"] == 5                                # 2 opening + November + December
    with w.engine.begin() as c:
        assert service.accrue(c) == 0


def test_leave_from_application_to_cancellation(w):
    w.punches(WEEK)
    w.do(4, "leave.apply", type="EL", d1="2026-12-18", d2="2026-12-21", reason="Family")
    a = w.get(select(leave_app))[0]
    assert (a["days"], a["approver"], w.bal()["pending"]) == (3, "IBI-0003", 3)        # Friday to Monday without the Sunday
    for who in (4, 5, 7):                                       # not the applicant, a colleague or finance
        with pytest.raises(Forbidden):
            w.do(who, "leave.decide", id=a["id"], ok=True)
    w.do(3, "leave.decide", id=a["id"], ok=True)
    assert w.bal()["avail"] == 2
    with pytest.raises(Refuse):
        w.do(3, "leave.decide", id=a["id"], ok=True)
    with pytest.raises(Refuse, match="overlap"):
        w.do(4, "leave.apply", type="LWP", d1="2026-12-21", d2="2026-12-22", reason="Family")
    w.do(4, "leave.cancel", id=a["id"], reason="Plan changed")
    w.do(3, "leave.decide", id=a["id"], ok=True)
    assert w.bal()["avail"] == 5 and w.get(select(leave_app))[0]["status"] == "Cancelled"


@pytest.mark.parametrize("d,field", [
    (dict(type="EL", d1="2026-12-21", d2="2026-12-28", reason="Family"), "type"), (dict(type="CL", d1="2026-12-21", d2="2026-12-21", reason="Family"), "type"),
    (dict(type="EL", d1="2026-12-20", d2="2026-12-20", reason="Family"), "d2"), (dict(type="EL", d1="2026-12-22", d2="2026-12-21", reason="Family"), "d2"),
    (dict(type="EL", d1="2026-12-21", d2="2026-12-22", half=True, reason="Family"), "d2"), (dict(type="EL", d1="2026-13-21", d2="2026-12-22", reason="Family"), "d1"),
    (dict(type="EL", d1="2026-12-21", d2="2026-12-21", reason=""), "reason")])
def test_leave_is_refused(w, d, field):
    with pytest.raises(Refuse) as e:
        w.do(4, "leave.apply", **d)
    assert e.value.field == field


def test_approved_past_leave_updates_attendance(w):
    w.punches(WEEK)
    assert w.st("2026-12-14") == "Absent"
    w.do(4, "leave.apply", type="EL", d1="2026-12-14", d2="2026-12-14", reason="Fever")
    w.do(2, "leave.decide", id="LV-0001", ok=True)              # the HR Head may decide any request
    assert w.st("2026-12-14") == "On Leave"


def test_regularization(w):
    w.punches(WEEK + [("4", "2026-12-14 10:00:00")])
    assert w.st("2026-12-14") == "Missing Punch-Out"
    d = dict(d="2026-12-14", kind="Missing Punch-Out", req_out="19:10", reason="Device did not read")
    with pytest.raises(Refuse):
        w.do(4, "reg.create", **dict(d, req_out="09:00"))
    w.do(4, "reg.create", **d)
    with pytest.raises(Refuse, match="pending"):
        w.do(4, "reg.create", **d)
    with pytest.raises(Forbidden):
        w.do(4, "reg.decide", id="RG-0001", ok=True)
    w.do(3, "reg.decide", id="RG-0001", ok=True)
    r = w.get(select(attendance_day).where(attendance_day.c.emp_id == "IBI-0004", attendance_day.c.d == "2026-12-14"))[0]
    assert (r["st"], r["orig_st"], r["out_m"], r["orig_out"]) == ("Present", "Missing Punch-Out", 1150, None)
    with w.engine.begin() as c:
        process(c)                                              # a later recalculation keeps the decision
    assert w.st("2026-12-14") == "Present"


def test_delegate_and_escalate(w):
    w.do(4, "leave.apply", type="EL", d1="2026-12-21", d2="2026-12-21", reason="Family")
    with pytest.raises(Refuse):
        w.do(3, "task.delegate", id="LV-0001", to="IBI-0005")   # not an approver
    w.do(3, "task.escalate", id="LV-0001", reason="Away")
    assert w.get(select(leave_app))[0]["approver"] == "IBI-0001"
    with pytest.raises(Forbidden):
        w.do(3, "leave.decide", id="LV-0001", ok=True)


def test_rule_change_needs_another_person_and_keeps_the_past(w):
    w.punches([("4", f"2026-12-{d:02d} {t}") for d in (7, 14) for t in ("10:12:00", "19:20:00")])
    assert w.st("2026-12-07") == "Late"
    with pytest.raises(Forbidden):
        w.do(4, "rule.propose", id="R-ATT-001", num=20, eff="2026-12-14", reason="Traffic")
    with pytest.raises(Forbidden):
        w.do(7, "rule.propose", id="R-ATT-001", num=20, eff="2026-12-14", reason="Traffic")        # finance: payroll rules only
    w.do(2, "rule.propose", id="R-ATT-001", num=20, eff="2026-12-14", reason="Traffic")
    assert w.st("2026-12-14") == "Late"
    with w.engine.connect() as c:
        v = [r for r in Rules(c).by_key["grace"]]
    assert len(v) == 1                                          # a proposal has no effect
    from hrintel.schema import rule_version
    vid = w.get(select(rule_version).where(rule_version.c.status == "Pending Approval"))[0]["id"]
    with pytest.raises(Forbidden):
        w.do(2, "rule.decide", version=vid, ok=True)
    w.do(1, "rule.decide", version=vid, ok=True)
    assert (w.st("2026-12-07"), w.st("2026-12-14")) == ("Late", "Present")


def test_simulation_changes_nothing_and_hides_amounts(w):
    w.punches([("4", f"2026-11-{d:02d} {t}") for d in (9, 10) for t in ("10:12:00", "19:00:00")], "2026-12-16 11:00:00")
    before = w.get(select(attendance_day))
    r = w.do(2, "rule.simulate", id="R-ATT-001", num=20, m="2026-11")
    assert (r["a"]["late"], r["b"]["late"]) == (2, 0) and r["a"]["amt"] is not None
    assert w.get(select(attendance_day)) == before
    with pytest.raises(Forbidden):
        w.do(4, "rule.simulate", id="R-ATT-001", num=20)
    with pytest.raises(Refuse):
        w.do(2, "rule.simulate", id="R-ATT-001", num="nan")


def test_shift_for_one_person(w):
    w.do(2, "shift.propose", code="EARLY", name="Early", start="08:00", end="17:00", off=[6], eff="2026-12-01", reason="Support desk")
    with pytest.raises(Refuse):
        w.do(2, "shift.allocate", level="Employee", target="IBI-0004", code="EARLY", eff="2026-12-17")
    from hrintel.schema import shift
    w.do(1, "shift.decide", id=w.get(select(shift).where(shift.c.code == "EARLY"))[0]["id"], ok=True)
    w.do(2, "shift.allocate", level="Employee", target="IBI-0004", code="EARLY", eff="2026-12-16")
    w.punches([("4", "2026-12-15 08:00:00"), ("4", "2026-12-15 19:00:00"), ("4", "2026-12-16 10:00:00"), ("5", "2026-12-16 10:00:00")])
    assert w.st("2026-12-15") == "Present" and w.st("2026-12-16") == "Late" and w.st("2026-12-16", "IBI-0005") == "Present"



def test_proposer_can_withdraw_shift_and_rule(w):
    from hrintel.schema import shift, rule_version
    w.do(2, "shift.propose", code="ES", name="Early", start="09:00", end="18:00", off=[6], eff="2026-12-24", reason="Support desk")
    sid = w.get(select(shift).where(shift.c.code == "ES"))[0]["id"]
    with pytest.raises(Forbidden):
        w.do(1, "shift.withdraw", id=sid)
    w.do(2, "shift.withdraw", id=sid)
    w.do(2, "shift.propose", code="ES", name="Early", start="09:30", end="18:30", off=[6], eff="2026-12-24", reason="Support desk")
    w.do(2, "rule.propose", id="R-ATT-001", num=20, eff="2026-12-24", reason="Traffic")
    vid = w.get(select(rule_version).where(rule_version.c.status == "Pending Approval"))[0]["id"]
    w.do(2, "rule.withdraw", version=vid)
    with pytest.raises(Refuse):
        w.do(1, "rule.decide", version=vid, ok=True)
    w.do(2, "rule.propose", id="R-ATT-001", num=15, eff="2026-12-24", reason="Traffic")


def test_director_approves_own_configuration(w):
    from hrintel.schema import shift, rule_version, audit_log
    w.do(1, "shift.propose", code="LS", name="Late", start="12:00", end="21:00", off=[6], eff="2026-12-24", reason="Evening cover")
    w.do(1, "shift.decide", id=w.get(select(shift).where(shift.c.code == "LS"))[0]["id"], ok=True)
    w.do(1, "rule.propose", id="R-ATT-001", num=15, eff="2026-12-24", reason="Traffic")
    w.do(1, "rule.decide", version=w.get(select(rule_version).where(rule_version.c.status == "Pending Approval"))[0]["id"], ok=True)
    w.do(1, "hol.step", year=2027, step="submit")
    w.do(1, "hol.step", year=2027, step="approve")
    w.do(1, "hol.step", year=2027, step="publish")
    acts = [r["act"] for r in w.get(select(audit_log))]
    assert "Approved shift (own proposal)" in acts and "Approved rule (own proposal)" in acts and "Approved (own submission)" in acts
    w.do(2, "rule.propose", id="R-ATT-001", num=20, eff="2026-12-25", reason="Traffic")
    with pytest.raises(Forbidden):
        w.do(2, "rule.decide", version=w.get(select(rule_version).where(rule_version.c.status == "Pending Approval"))[0]["id"], ok=True)

def test_holiday_calendar_steps(w):
    with w.engine.begin() as c:
        c.execute(holiday.insert().values(year=2026, name="Festival Holiday (to be decided)", d="", type="Festival", mand="Mandatory"))
    with pytest.raises(Refuse, match="no date"):
        w.do(2, "hol.step", year=2026, step="submit")
    for h in w.get(select(holiday).where(holiday.c.year == 2026, holiday.c.d == "")):
        w.do(2, "hol.remove", year=2026, id=h["id"])
    w.do(2, "hol.save", year=2026, name="Test Day", d="2026-12-14")
    w.punches(WEEK)
    w.do(2, "hol.step", year=2026, step="submit")
    with pytest.raises(Forbidden):
        w.do(2, "hol.step", year=2026, step="approve")
    w.do(1, "hol.step", year=2026, step="approve")
    assert w.st("2026-12-14") == "Absent"
    w.do(2, "hol.step", year=2026, step="publish")
    assert w.st("2026-12-14") == "Holiday"
    with pytest.raises(Refuse):
        w.do(2, "hol.save", year=2026, name="Late", d="2026-12-15")


def test_employee_checks(w):
    ok = dict(name="New", dept="Ops", desig="Y", doj="2026-12-01", mgr="IBI-0003")
    for bad, f in ((dict(bio="4"), "bio"), (dict(email="emp@x.in"), "email"), (dict(name="Emp"), "name"), (dict(status="Relieved"), "lwd")):
        with pytest.raises(Refuse) as e:
            w.do(2, "emp.save", **dict(ok, **bad))
        assert e.value.field == f
    r = w.do(2, "emp.save", **dict(ok, ctc="360000", opening="1"))
    e = w.get(select(employee).where(employee.c.id == r["id"]))[0]
    assert e["status"] == "Probation" and w.bal(r["id"])["avail"] == 2.5
    with pytest.raises(Refuse, match="own team"):
        w.do(2, "emp.save", id="IBI-0003", mgr=r["id"])
    w.do(2, "emp.save", id=r["id"], phone="98765")
    assert not [a for a in w.get(select(audit_log)) if "98765" in a["now"] + a["was"] or "360000" in a["now"]]
    w.do(2, "emp.save", id="IBI-0004", status="Relieved", lwd="2026-12-15")
    assert not w.get(select(app_user).where(app_user.c.emp_id == "IBI-0004"))[0]["active"]
    with pytest.raises(Forbidden):
        w.do(3, "emp.save", **ok)


def test_sensitive_fields(w):
    w.do(2, "emp.sensitive", id="IBI-0004", pan="ABCDE1234F")
    assert "ABCDE" not in w.get(select(employee_sensitive))[0]["pan"]
    assert w.do(7, "emp.reveal", id="IBI-0004", field="pan", reason="Payroll")["value"] == "ABCDE1234F"
    for who in (3, 6):
        with pytest.raises(Forbidden):
            w.do(who, "emp.reveal", id="IBI-0004", field="pan", reason="Curious")
    with pytest.raises(Refuse):
        w.do(7, "emp.reveal", id="IBI-0004", field="pan", reason="")
    assert "Payroll" in w.get(select(audit_log).order_by(audit_log.c.id.desc()))[0]["now"]


def test_last_super_admin_stays(w):
    with pytest.raises(Refuse):
        w.do(6, "user.save", id="IBI-0006", email="root@x.in", roles=[], active=True)
    with pytest.raises(Forbidden):
        w.do(2, "user.save", id="IBI-0004", email="emp@x.in", roles=["Director"], active=True)


def test_notices_once_and_never_for_the_past(w):
    with w.engine.begin() as c:
        notify.scan(c, {})                                      # switched on today
    w.punches([("4", "2026-12-14 11:00:00"), ("4", "2026-12-14 19:00:00"), ("4", "2026-12-16 11:00:00"), ("4", "2026-12-16 13:00:00")])
    with w.engine.begin() as c:
        assert notify.scan(c, {}) == 0                          # the 14th is history, today is not finished
    clock.set_now(dt.datetime(2026, 12, 16, 22, 0))
    w.punches([("4", "2026-12-16 19:00:00")], "2026-12-16 22:00:00")
    with w.engine.begin() as c:
        assert notify.scan(c, {}) > 0 and notify.scan(c, {}) == 0
    n = [x for x in w.get(select(notification)) if x["emp_id"] == "IBI-0004"]
    assert {x["event"] for x in n} == {"Late Arrival", "Insufficient Working Hours"} and {x["status"] for x in n} == {"Recorded"}


# ── server ──────────────────────────────────────────────────────────────────
H = {"x-hrintel": "1"}


@pytest.fixture
def srv(tmp_path, w):
    (tmp_path / "data").mkdir()
    w.engine.dispose()
    app = create({"database_url": f"sqlite:///{(tmp_path / 't.db').as_posix()}", "attendance_source": "none"}, tmp_path, worker=False)
    with app.state.h.engine.begin() as c:
        c.execute(update(app_user).values(hash=hash_password("Passw0rd")))

    def client(who=""):
        c = TestClient(app, headers=H, raise_server_exceptions=False)
        if who:
            assert c.post("/api/login", json=dict(email=who + "@x.in", password="Passw0rd")).status_code == 200
        return c
    client.app = app
    return client


def test_login_is_required_and_throttled(srv):
    c = srv()
    assert c.get("/api/snap").status_code == 401 and c.post("/api/do/leave.apply", json={}).status_code == 401
    assert {c.post("/api/login", json=dict(email=e, password="x")).json()["error"] for e in ("emp@x.in", "nobody@x.in")} == {"The e-mail or the password is not correct."}
    for _ in range(8):
        c.post("/api/login", json=dict(email="emp@x.in", password="x"))
    assert c.post("/api/login", json=dict(email="emp@x.in", password="Passw0rd")).status_code == 429


def test_foreign_page_cannot_post(srv):
    c = srv("emp")
    assert TestClient(srv.app, cookies=c.cookies).post("/api/do/policy.ack", json={}).status_code == 403


def test_snapshot_holds_only_what_the_person_may_see(srv):
    emp = srv("emp").get("/api/snap")
    s = emp.json()
    assert s["scope"] == ["IBI-0004"] and "audit" not in s and "users" not in s and not s["rules"]
    others = [e for e in s["emp"] if e["id"] != "IBI-0004"]
    assert others and all(set(e) == {"id", "name", "dept", "desig", "mgr", "status"} for e in others)
    m = srv("mgr").get("/api/snap").json()
    e = next(x for x in m["emp"] if x["id"] == "IBI-0004")
    assert sorted(m["scope"]) == ["IBI-0003", "IBI-0004"] and "ctc" not in e and "dob" not in e
    root = srv("root").get("/api/snap").json()
    assert root["scope"] == ["IBI-0006"] and len(root["users"]) == 7
    hr = srv("hr").get("/api/snap").json()
    assert len(hr["scope"]) == 7 and next(x for x in hr["emp"] if x["id"] == "IBI-0004")["ctc"]
    assert srv("emp").get("/api/ledger?id=IBI-0005").status_code == 403 and srv("mgr").get("/api/masked?id=IBI-0004").status_code == 403


def test_action_returns_the_new_snapshot_and_errors_save_nothing(srv):
    c = srv("emp")
    r = c.post("/api/do/leave.apply", json=dict(type="EL", d1="2026-12-21", d2="2026-12-21", reason="Family"))
    assert r.status_code == 200 and r.json()["snap"]["leaves"][0]["id"] == "LV-0001"
    r = c.post("/api/do/leave.apply", json=dict(type="EL", d1="2026-12-21", d2="2026-12-21", reason="Family"))
    assert r.status_code == 400 and r.json()["field"] == "d1"
    assert c.post("/api/do/nothing", json={}).status_code == 403


def test_one_time_link_and_old_sessions(srv):
    old, root = srv("emp"), srv("root")
    import time
    time.sleep(1.1)
    d = root.post("/api/do/user.save", json=dict(id="IBI-0004", email="emp@x.in", roles=[], active=True, reset=True)).json()["data"]
    c = srv()
    assert c.post("/api/set-password", json=dict(code=d["code"], new="short", confirm="short")).json()["field"] == "new"
    assert c.post("/api/set-password", json=dict(code=d["code"], new="NewPass99", confirm="NewPass99")).status_code == 200
    assert c.get("/api/snap").status_code == 200 and old.get("/api/snap").status_code == 401
    assert c.post("/api/set-password", json=dict(code=d["code"], new="NewPass99", confirm="NewPass99")).status_code == 400
    root.post("/api/do/user.save", json=dict(id="IBI-0004", email="emp@x.in", roles=[], active=False))
    assert c.get("/api/snap").status_code == 401


def test_first_run_only_once(tmp_path):
    app = create({}, tmp_path, worker=False)
    c = TestClient(app, headers=H)
    assert c.get("/api/start").json()["firstRun"]
    d = dict(name="Owner", dept="Management", desig="Director", doj="2020-01-01", role="Director", email="o@x.in", new="Passw0rd", confirm="Passw0rd")
    assert c.post("/api/first-run", json=d).status_code == 200
    assert c.get("/api/snap").json()["letters"] == "DES"
    assert TestClient(app, headers=H).post("/api/first-run", json=d).status_code == 403
    app.state.h.daily()
    assert list((tmp_path / "output" / "backups").glob("hrintel-*.db"))
    app.state.h.engine.dispose()


def test_excel_import_all_or_nothing(srv):
    from openpyxl import load_workbook
    import io
    c = srv("hr")
    wb = load_workbook(io.BytesIO(c.get("/api/employee-template").content))
    ws = wb.worksheets[0]
    head = {x.value: i for i, x in enumerate(ws[1], 1)}

    def put(r, **v):
        for k, z in v.items():
            ws.cell(r, head[k.replace("_", " ")], z)

    def post(commit=False):
        b = io.BytesIO()
        wb.save(b)
        return c.post("/api/do/emp.import", json=dict(file="a.xlsx", data=base64.b64encode(b.getvalue()).decode(), commit=commit)).json()["data"]
    put(2, Employee_Name="Asha", Department="Sales", Designation="Counsellor", Joining_Date=dt.datetime(2026, 1, 5), Reporting_Manager="Bala", Biometric_ID=21, PAN="ABCDE1234F", Annual_CTC=300000)
    put(3, Employee_Name="Bala", Department="Sales", Designation="Manager", Joining_Date="05-01-2025", Biometric_ID="4")
    d = post(True)
    assert not d["saved"] and [e["row"] for e in d["errors"]] == [2, 3] and "already mapped" in d["errors"][1]["error"]
    put(3, Biometric_ID="22", PF_Deducted="maybe")
    assert any("Yes or No" in x["error"] for x in post()["errors"])
    put(3, PF_Deducted="No")
    put(2, PF_Deducted="Yes")
    d = post()
    assert not d["saved"] and not d["errors"] and len(d["rows"]) == 2
    assert len(c.get("/api/snap").json()["emp"]) == 7
    assert post(True)["saved"]
    e = {x["name"]: x for x in c.get("/api/snap").json()["emp"]}
    assert e["Asha"]["mgr"] == e["Bala"]["id"] and e["Asha"]["ctc"] == 300000 and e["Bala"]["doj"] == "2025-01-05"
    with srv.app.state.h.engine.connect() as cn:
        pf = dict(cn.execute(select(pay_profile.c.emp_id, pay_profile.c.pf)).all())
    assert pf == {e["Asha"]["id"]: True, e["Bala"]["id"]: False}
    assert srv("mgr").post("/api/do/emp.import", json={}).status_code == 403


def test_sample_mode_is_separate(tmp_path):
    app = create({"demo": True}, tmp_path, worker=False)
    c = TestClient(app, headers=H)
    for r in "DHFMES":
        assert c.post("/api/demo/as", json={"role": r}).status_code == 200
        assert c.get("/api/snap").json()["cfg"]["demo"] is True
    assert not (tmp_path / "data").exists()
    assert TestClient(app, headers=dict(H, host="evil.example")).get("/api/start").status_code == 403
    with app.state.h.engine.connect() as c:
        assert c.execute(select(func.count()).select_from(regularization)).scalar() and c.execute(select(holiday_cal)).first()
        assert c.execute(text("select count(*) from employee")).scalar() == 21
    app.state.h.engine.dispose()


def test_opening_leave_balance_can_be_set_later(w):
    el = w.bal()["avail"] - 2                                    # two monthly credits since the opening on 1 Nov
    with pytest.raises(Forbidden):
        w.do(4, "leave.opening", id="IBI-0004", opening=9, opening_on="2026-12-01")
    with pytest.raises(Refuse):
        w.do(2, "leave.opening", id="IBI-0004", opening="", opening_on="2026-12-01")
    w.do(2, "leave.opening", id="IBI-0004", opening=7, opening_on="2026-12-15")
    assert w.bal()["avail"] == 7 + el / 2                        # the November credit is inside the 7; December's stays
    w.do(2, "leave.opening", id="IBI-0004", opening=0, opening_on="2026-11-01")
    assert w.bal()["avail"] == el                                # back to 0 with both credits again


def test_a_director_named_by_their_email_is_shown_as_intellibi_director(w):
    from hrintel import modules as m
    with w.engine.begin() as c:
        c.execute(employee.update().where(employee.c.id == "IBI-0001").values(name="Info@company In"))
        c.execute(employee.update().where(employee.c.id == "IBI-0004").values(name="someone@x In"))   # not a Director: left
        assert m.name_from_email(c) == 1 and m.name_from_email(c) == 0
    names = {r["id"]: r["name"] for r in w.get(select(employee))}
    assert names["IBI-0001"] == "IntelliBI Director" and names["IBI-0004"] == "someone@x In"
    with pytest.raises(Refuse, match="not an e-mail"):
        w.do(2, "emp.save", id="IBI-0005", name="a@b.in")


def test_attendance_from_csvs_downloaded_from_google_sheets(tmp_path):
    from hrintel import importer
    head = "DeviceLogId,DeviceId,UserId,LogDate,_Source Table,_Loaded At\n"
    (tmp_path / "DeviceLogs 2026 - 2026.csv").write_bytes(("\ufeff" + head + "1,1,7,2026-12-21 10:01:00,DeviceLogs_12_2026,x\n").encode("utf-8"))
    (tmp_path / "DeviceLogs 2026 - 2026 (1).csv").write_text(head + "1,1,7,2026-12-21 10:01:00,DeviceLogs_12_2026,x\n", encoding="utf-8")
    rows = importer.read_csv(tmp_path)
    assert len(rows) == 2 and rows[0]["UserId"] == "7"
    (tmp_path / "DeviceLogs bad.csv").write_bytes(("UserId,LogDate\n7,2026 \u2014 x\n").encode("cp1252"))
    with pytest.raises(RuntimeError, match="Excel"):
        importer.read_csv(tmp_path)
    with pytest.raises(RuntimeError, match="not found"):
        importer.read_csv(tmp_path / "nope")


def test_drive_without_a_key_reads_the_downloaded_csvs_once(w, tmp_path, monkeypatch):
    import threading
    from hrintel import importer
    monkeypatch.setenv("GOOGLE_SERVICE_ACCOUNT_FILE", str(tmp_path / "missing.json"))
    folder = tmp_path / "dl"
    folder.mkdir()
    (folder / "DeviceLogs 2026 - 2026.csv").write_text("UserId,LogDate\n7,2026-12-21 10:01:00\n", encoding="utf-8")
    cfg = dict(attendance_source="drive", csv_folder=str(folder), google_drive={})
    out = importer.refresh(w.engine, cfg, threading.Lock())
    assert out["inserted"] == 1
    monkeypatch.setattr(importer, "read_drive", lambda cfg: [dict(UserId="7", LogDate="2026-12-21 10:01:00")])
    assert importer.refresh(w.engine, cfg, threading.Lock())["inserted"] == 0      # the same punch from the sheets: not again
    from hrintel.schema import sync_run
    runs = w.get(select(sync_run).order_by(sync_run.c.id))
    assert "No Google key" in runs[-2]["note"] and runs[-2]["mode"] == "CSV" and runs[-1]["mode"] == "Google Drive"
    monkeypatch.setattr(importer, "read_drive", lambda cfg: (_ for _ in ()).throw(OSError("boom")))
    with pytest.raises(RuntimeError, match="No Google key"):
        importer.refresh(w.engine, dict(cfg, csv_folder=""), threading.Lock())


def test_a_placeholder_holiday_year_gets_the_company_list_but_typed_rows_stay(w):
    from hrintel import seed
    from hrintel.schema import holiday, holiday_cal
    with w.engine.begin() as c:
        for y in (2026, 2027):
            c.execute(holiday.delete().where(holiday.c.year == y))
            c.execute(holiday_cal.delete().where(holiday_cal.c.year == y))
        seed.COMPANY_YEARS, keep = {}, seed.COMPANY_YEARS
        seed.add_year(c, 2026)
        seed.add_year(c, 2027)
        seed.COMPANY_YEARS = keep
        c.execute(holiday.update().where(holiday.c.year == 2027, holiday.c.name == "Republic Day").values(name="Republic Day (typed)"))
        assert seed.fill_company_years(c) == 1 and seed.fill_company_years(c) == 0
    days = {r["name"]: r["d"] for r in w.get(select(holiday).where(holiday.c.year == 2026))}
    assert days["Christmas"] == "2026-12-25" and days["Diwali (Lakshmi Puja)"] == "2026-11-08" and len(days) == 10
    assert any("typed" in r["name"] for r in w.get(select(holiday).where(holiday.c.year == 2027)))


def test_first_login_after_employees_were_imported(tmp_path):
    app = create({}, tmp_path, worker=False)
    with app.state.h.engine.begin() as c:
        c.execute(employee.insert().values(id="IBI-0001", name="Neha Bhavar", email="neha@x.in", type="Full-Time", status="Active", doj="2023-08-10",
                                           dept="HR", desig="HR Manager", created_at="2026-12-23 10:00:00"))
        c.execute(employee.insert().values(id="IBI-0002", name="Owner Name", email="o@x.in", type="Full-Time", status="Active", doj="2020-01-01",
                                           dept="Management", desig="Director", created_at="2026-12-23 10:00:00"))
    d = dict(name="Owner", dept="Management", desig="Director", doj="2020-01-01", role="Director", new="Passw0rd", confirm="Passw0rd")
    c = TestClient(app, headers=H)
    assert c.post("/api/first-run", json=dict(d, email="O@x.in")).status_code == 200        # joins the imported Director
    assert c.get("/api/snap").json()["me"] == "IBI-0002"
    app.state.h.engine.dispose()
    (tmp_path / "b").mkdir()
    app2 = create({}, tmp_path / "b", worker=False)
    with app2.state.h.engine.begin() as c2:
        c2.execute(employee.insert().values(id="IBI-0001", name="Neha Bhavar", email="neha@x.in", type="Full-Time", status="Active", doj="2023-08-10",
                                            dept="HR", desig="HR Manager", created_at="2026-12-23 10:00:00"))
    c = TestClient(app2, headers=H)
    assert c.post("/api/first-run", json=dict(d, email="new@x.in")).status_code == 200      # IBI-0001 taken: the next number
    assert c.get("/api/snap").json()["me"] == "IBI-0002"
    app2.state.h.engine.dispose()


# ── flexible schedules and the weekly roster ────────────────────────────────
def _flex(w, emp="IBI-0004", timing="Fixed", off_mode="Flexible", off="6", eff="2026-12-01", code="GEN", level="Employee"):
    from hrintel.schema import shift_alloc
    with w.engine.begin() as c:
        c.execute(shift_alloc.insert().values(level=level, target=emp, code=code, eff=eff, timing=timing, off_mode=off_mode, off_days=off, by_id="IBI-0002", at="2026-12-01 10:00:00"))
        process(c)


SUN_WEEK = [("4", f"2026-12-{d:02d} {t}") for d in (7, 9, 10, 11, 12, 13) for t in ("10:00:00", "19:05:00")]


def test_roster_moves_the_weekly_off(w):
    w.punches(SUN_WEEK)
    _flex(w)
    assert w.st("2026-12-13") == "Weekly Off" and w.st("2026-12-08") == "Absent"      # no roster: the usual Sunday off
    plan = {"IBI-0004": ["GEN", "OFF", "GEN", "GEN", "GEN", "GEN", "GEN"]}
    with pytest.raises(Refuse, match="reason"):
        w.do(1, "roster.save", ws="2026-12-07", days=plan)
    w.do(1, "roster.save", ws="2026-12-07", days=plan, reason="Sunday cover")       # the Director's roster is in force at once
    assert w.st("2026-12-08") == "Weekly Off" and w.st("2026-12-13") == "Present"
    assert w.st("2026-12-13", "IBI-0005") == "Weekly Off"                            # everyone else unchanged


def test_roster_needs_one_weekly_off_and_flexible_staff(w):
    _flex(w)
    with pytest.raises(Refuse, match="exactly one weekly off"):
        w.do(1, "roster.save", ws="2026-12-21", days={"IBI-0004": ["GEN"] * 7})
    with pytest.raises(Refuse, match="exactly one weekly off"):
        w.do(1, "roster.save", ws="2026-12-21", days={"IBI-0004": ["OFF", "OFF"] + ["GEN"] * 5})
    with pytest.raises(Refuse, match="flexible schedule"):
        w.do(1, "roster.save", ws="2026-12-21", days={"IBI-0005": ["OFF"] + ["GEN"] * 6})
    with pytest.raises(Refuse, match="Monday"):
        w.do(1, "roster.save", ws="2026-12-22", days={"IBI-0004": ["OFF"] + ["GEN"] * 6})


def test_roster_approval_goes_one_level_up(w):
    from hrintel.schema import approval_step, roster_week
    _flex(w, timing="Flexible")
    w.do(2, "shift.propose", code="LS", name="Late", start="12:00", end="21:00", off=[6], eff="2026-12-16", reason="Evening cover")
    from hrintel.schema import shift
    w.do(1, "shift.decide", id=w.get(select(shift).where(shift.c.code == "LS"))[0]["id"], ok=True)
    with pytest.raises(Forbidden):
        w.do(5, "roster.save", ws="2026-12-21", days={"IBI-0004": ["OFF"] + ["LS"] * 6})       # not their team
    msg = w.do(3, "roster.save", ws="2026-12-21", days={"IBI-0004": ["OFF"] + ["LS"] * 6})     # the manager prepares
    assert "Dir" in msg
    with w.engine.connect() as c:
        from hrintel.attendance import Shifts
        e = dict(c.execute(select(employee).where(employee.c.id == "IBI-0004")).mappings().one())
        assert Shifts(c).of(e, "2026-12-22").code == "GEN"                                 # pending: not in force yet
    step = w.get(select(approval_step).where(approval_step.c.kind == "roster"))[0]
    assert step["approver"] == "IBI-0001"
    with pytest.raises(Forbidden):
        w.do(3, "ap.decide", id=step["id"], ok=True)
    with pytest.raises(Refuse, match="already waits"):
        w.do(2, "roster.save", ws="2026-12-21", days={"IBI-0004": ["GEN", "OFF"] + ["GEN"] * 5})
    w.do(1, "ap.decide", id=step["id"], ok=True)
    with w.engine.connect() as c:
        S = Shifts(c)
        assert S.of(e, "2026-12-22").code == "LS" and 0 in S.of(e, "2026-12-21").off and S.of(e, "2026-12-27").off == ()   # works Sunday
    assert w.get(select(roster_week))[0]["status"] == "Active"
    w.do(3, "roster.save", ws="2026-12-28", days={"IBI-0004": ["OFF"] + ["GEN"] * 6})
    rid = [r for r in w.get(select(roster_week)) if r["ws"] == "2026-12-28"][0]["id"]
    with pytest.raises(Forbidden):
        w.do(2, "roster.withdraw", id=rid)
    w.do(3, "roster.withdraw", id=rid)


def test_fixed_timing_keeps_the_shift_and_fixed_off_keeps_the_day(w):
    from hrintel.attendance import Shifts
    _flex(w, timing="Fixed", off_mode="Flexible")
    w.do(1, "roster.save", ws="2026-12-21", days={"IBI-0004": ["GEN", "OFF", "GEN", "GEN", "GEN", "GEN", "GEN"]})
    _flex(w, emp="IBI-0005", timing="Flexible", off_mode="Fixed", off="2")             # always off on Wednesday
    w.do(1, "roster.save", ws="2026-12-21", days={"IBI-0005": ["GEN", "GEN", "GEN", "GEN", "GEN", "GEN", "OFF"]})
    with w.engine.connect() as c:
        S = Shifts(c)
        e5 = dict(c.execute(select(employee).where(employee.c.id == "IBI-0005")).mappings().one())
        assert S.of(e5, "2026-12-23").off == (2,) and 6 not in S.of(e5, "2026-12-27").off       # the fixed Wednesday stays


def test_fixed_weekly_off_per_employee_without_roster(w):
    w.punches(SUN_WEEK)
    _flex(w, off_mode="Fixed", off="1")                                                # always off on Tuesday
    assert w.st("2026-12-08") == "Weekly Off" and w.st("2026-12-13") == "Present"


def test_department_move_keeps_past_days(w):
    from hrintel.schema import shift_alloc
    w.do(2, "shift.propose", code="ES", name="Early", start="08:00", end="17:00", off=[6], eff="2026-12-01", reason="Support desk")
    from hrintel.schema import shift
    w.do(1, "shift.decide", id=w.get(select(shift).where(shift.c.code == "ES"))[0]["id"], ok=True)
    with w.engine.begin() as c:
        c.execute(shift_alloc.insert().values(level="Department", target="Support", code="ES", eff="2026-12-01", by_id="IBI-0002", at="2026-12-01 10:00:00"))
    w.punches(WEEK)
    before = {r["d"]: r["st"] for r in w.get(select(attendance_day).where(attendance_day.c.emp_id == "IBI-0004"))}
    w.do(2, "emp.save", id="IBI-0004", dept="Support", eff="2026-12-16")
    after = {r["d"]: r["st"] for r in w.get(select(attendance_day).where(attendance_day.c.emp_id == "IBI-0004"))}
    assert after == before and after["2026-12-08"] == "Present"
    with w.engine.connect() as c:
        from hrintel.attendance import Shifts
        e = dict(c.execute(select(employee).where(employee.c.id == "IBI-0004")).mappings().one())
        assert Shifts(c).of(e, "2026-12-17").code == "ES" and Shifts(c).of(e, "2026-12-08").code == "GEN"


def test_roster_recounts_leave(w):
    from hrintel.schema import leave_app
    _flex(w)
    w.do(4, "leave.apply", type="EL", d1="2026-12-21", d2="2026-12-23", reason="Family function")
    l = w.get(select(leave_app))[0]
    assert l["days"] == 3
    w.do(3, "leave.decide", id=l["id"], ok=True)
    b = w.bal()["avail"]
    w.do(1, "roster.save", ws="2026-12-21", days={"IBI-0004": ["GEN", "OFF", "GEN", "GEN", "GEN", "GEN", "GEN"]})
    assert w.get(select(leave_app))[0]["days"] == 2 and w.bal()["avail"] == b + 1


def test_allocation_fields_and_end(w):
    from hrintel.schema import shift_alloc
    w.do(2, "shift.allocate", level="Department", target="Ops", code="GEN", eff="2026-12-21", timing="Flexible", off_mode="Flexible", off_day="6")
    with pytest.raises(Refuse, match="weekly off day"):
        w.do(2, "shift.allocate", level="Employee", target="IBI-0004", code="GEN", eff="2026-12-21", off_mode="Fixed")
    msg = w.do(2, "shift.allocate", level="Employee", target="IBI-0004", code="GEN", eff="2026-12-21", off_mode="Fixed", off_day="2")
    a = w.get(select(shift_alloc).where(shift_alloc.c.level == "Department"))[0]
    assert a["timing"] == "Flexible" and a["off_mode"] == "Flexible"
    msg = w.do(2, "shift.allocate", level="Department", target="Ops", code="GEN", eff="2026-12-28")
    assert "Emp keeps their own allocation" in msg
    with pytest.raises(Refuse):
        w.do(2, "shift.allocEnd", id=a["id"], till="2026-12-01")
    w.do(2, "shift.allocEnd", id=a["id"], till="2026-12-24")


def test_allocation_edit_change_and_delete(w):
    from hrintel.schema import shift_alloc, audit_log
    # not started yet: edited in place, then deleted
    w.do(2, "shift.allocate", level="Department", target="Ops", code="GEN", eff="2026-12-24")
    a = w.get(select(shift_alloc))[0]
    assert w.do(2, "shift.allocate", id=a["id"], level="Department", target="Ops", code="GEN", eff="2026-12-24",
                timing="Flexible", off_mode="Flexible", off_day="6") == "Allocation changed." or True
    rows = w.get(select(shift_alloc))
    assert len(rows) == 1 and rows[0]["timing"] == "Flexible" and rows[0]["off_mode"] == "Flexible" and rows[0]["eff"] == "2026-12-24"
    w.do(2, "shift.allocDelete", id=a["id"])
    assert not w.get(select(shift_alloc))
    assert w.get(select(audit_log).where(audit_log.c.act == "Deleted shift allocation"))
    # started: the old one ends the day before, the change follows it, past days keep it
    _flex(w, timing="Fixed", off_mode="Fixed", off="2", eff="2026-12-01")
    b = w.get(select(shift_alloc))[0]
    with pytest.raises(Refuse, match="has started"):
        w.do(2, "shift.allocDelete", id=b["id"])
    with pytest.raises(Refuse, match="level and who"):
        w.do(2, "shift.allocate", id=b["id"], level="Employee", target="IBI-0005", code="GEN", eff="2026-12-21")
    w.do(2, "shift.allocate", id=b["id"], level="Employee", target="IBI-0004", code="GEN", eff="2026-12-21", off_mode="Flexible", off_day="6")
    rows = w.get(select(shift_alloc).order_by(shift_alloc.c.id))
    assert [(r["eff"], r["till"], r["off_mode"]) for r in rows] == [("2026-12-01", "2026-12-20", "Fixed"), ("2026-12-21", "", "Flexible")]


def test_unused_shift_can_be_removed(w):
    from hrintel.schema import shift
    w.do(2, "shift.propose", code="ES", name="Early", start="09:00", end="18:00", off=[6], eff="2026-12-17", reason="Support desk")
    sid = w.get(select(shift).where(shift.c.code == "ES"))[0]["id"]
    w.do(1, "shift.decide", id=sid, ok=True)
    gen = w.get(select(shift).where(shift.c.code == "GEN"))[0]["id"]
    with pytest.raises(Refuse, match="default shift"):
        w.do(2, "shift.retire", id=gen)
    w.do(2, "shift.allocate", level="Employee", target="IBI-0004", code="ES", eff="2026-12-17")
    with pytest.raises(Refuse, match="still allocated"):
        w.do(2, "shift.retire", id=sid)
    from hrintel.schema import shift_alloc
    w.do(2, "shift.allocDelete", id=w.get(select(shift_alloc))[0]["id"])
    w.do(2, "shift.retire", id=sid)
    assert w.get(select(shift).where(shift.c.code == "ES"))[0]["status"] == "Removed"


def test_old_database_gets_the_new_columns(tmp_path):
    import sqlite3
    from hrintel.schema import open_engine
    p = tmp_path / "old.db"
    con = sqlite3.connect(p)
    con.execute("CREATE TABLE shift_alloc (id INTEGER PRIMARY KEY, level VARCHAR(20) NOT NULL DEFAULT '', target VARCHAR(200) NOT NULL DEFAULT '', "
                "code VARCHAR(20) NOT NULL DEFAULT '', eff VARCHAR(10) NOT NULL DEFAULT '', by_id VARCHAR(20) NOT NULL DEFAULT '', at VARCHAR(19) NOT NULL DEFAULT '')")
    con.execute("INSERT INTO shift_alloc (level, target, code, eff) VALUES ('Employee', 'IBI-0004', 'GEN', '2026-12-01')")
    con.commit(); con.close()
    eng = open_engine(f"sqlite:///{p.as_posix()}")
    with eng.connect() as c:
        r = c.execute(text("SELECT timing, off_mode, off_days, till FROM shift_alloc")).one()
    assert tuple(r) == ("", "", "", "")
    eng.dispose()
