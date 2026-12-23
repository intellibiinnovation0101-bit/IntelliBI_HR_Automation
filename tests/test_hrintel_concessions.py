"""HRIntel: attendance concessions of a shift allocation, and comp off for work on a holiday."""
import datetime as dt
import sys
from pathlib import Path

import pytest
from sqlalchemy import insert, select, text, update

sys.path[:0] = [str(Path(__file__).resolve().parent)]
from test_hrintel import World, _clock, w  # noqa: E402,F401

from hrintel import clock, compoff, modules, notify, service, snapshot  # noqa: E402
from hrintel.access import Forbidden, Refuse  # noqa: E402
from hrintel.attendance import process  # noqa: E402
from hrintel.schema import (approval_step, attendance_day, audit_log, comp_off, comp_use, employee, holiday, holiday_cal, leave_app, leave_type,  # noqa: E402
                            notification, open_engine, regularization, rule_version, shift_alloc)

EMP = "IBI-0004"
BOTH = dict(early_on=True, early_min="30", early_n="2", late_on=True, late_min="30", late_n="2")


def at(d, h=12):
    clock.set_now(dt.datetime.fromisoformat(d).replace(hour=h))


def allot(w, eff="2026-12-01", level="Department", target="Ops", **k):
    v = dict(late_min=0, late_n=0, early_min=0, early_n=0)
    v.update(k)
    with w.engine.begin() as c:
        c.execute(insert(shift_alloc).values(level=level, target=target, code="GEN", eff=eff, by_id="IBI-0002", at=clock.stamp(), **v))


ALL = dict(late_min=30, late_n=2, early_min=30, early_n=2)


def week(w, days, covered="2026-12-16 11:00:00"):
    w.punches([("4", f"{d} {t}:00") for d, *ts in days for t in ts], covered)


def rec(w, d, i=EMP):
    return w.get(select(attendance_day).where(attendance_day.c.emp_id == i, attendance_day.c.d == d))[0]


SAMPLE = [("2026-12-07", "10:20", "19:00"), ("2026-12-08", "10:00", "18:30"), ("2026-12-09", "10:25", "18:40"), ("2026-12-10", "10:00", "18:45"),
          ("2026-12-11", "10:45", "19:00"), ("2026-12-14", "10:15", "19:00"), ("2026-12-15", "10:00", "18:29")]


def test_sample_week_of_the_proposal(w):  # noqa: F811
    allot(w, **ALL)
    week(w, SAMPLE)
    got = [(r["st"], r["late_ok"], r["early_ok"], r["short"]) for d, *_ in SAMPLE for r in [rec(w, d)]]
    assert got == [("Present", 20, 0, 0), ("Present", 0, 30, 0), ("Present", 25, 20, 0), ("Early Departure", 0, 0, 15), ("Late", 0, 0, 45),
                   ("Present", 15, 0, 0), ("Early Departure", 0, 0, 31)]
    r = rec(w, "2026-12-09")
    assert (r["in_m"], r["out_m"], r["work"], r["eff"], r["credit"], r["conc"]) == (625, 1120, 495, 495, 540, "Late Arrival 2 of 2 · Early Departure 2 of 2")


def test_without_a_concession_nothing_changes(w):  # noqa: F811
    week(w, SAMPLE)
    before = w.get(select(attendance_day).order_by(attendance_day.c.emp_id, attendance_day.c.d))
    allot(w, level="Employee", target="IBI-0005", **ALL)
    with w.engine.begin() as c:
        process(c)
    after = w.get(select(attendance_day).order_by(attendance_day.c.emp_id, attendance_day.c.d))
    assert before == after and all(not r["conc"] for r in after)


def test_kinds_are_independent_and_the_most_specific_allocation_wins(w):  # noqa: F811
    allot(w, early_min=30, early_n=1)
    week(w, [("2026-12-07", "10:20", "18:40")])
    r = rec(w, "2026-12-07")
    assert (r["st"], r["late"], r["early_ok"], r["short"]) == ("Late", 20, 20, 20)
    allot(w, level="Employee", target=EMP)                  # their own allocation has none
    with w.engine.begin() as c:
        process(c)
    assert (rec(w, "2026-12-07")["early"], rec(w, "2026-12-07")["conc"]) == (20, "")


def test_a_concession_starts_on_its_date(w):  # noqa: F811
    allot(w, eff="2026-12-09", **ALL)
    week(w, [("2026-12-08", "10:00", "18:30"), ("2026-12-09", "10:00", "18:30")])
    assert (rec(w, "2026-12-08")["st"], rec(w, "2026-12-09")["st"]) == ("Early Departure", "Present")


def test_grace_half_day_absence_and_leave_use_nothing(w):  # noqa: F811
    allot(w, late_min=30, late_n=1, early_min=240, early_n=1)
    week(w, [("2026-12-07", "10:08", "19:10"), ("2026-12-08", "10:20", "13:30"), ("2026-12-10", "10:08", "19:00")])
    assert rec(w, "2026-12-07")["conc"] == "" and rec(w, "2026-12-08")["st"] == "Half Day" and rec(w, "2026-12-08")["conc"] == ""
    assert (rec(w, "2026-12-09")["st"], rec(w, "2026-12-09")["conc"]) == ("Absent", "")
    r = rec(w, "2026-12-10")                                  # 10:08 to 19:00 would be 8 minutes short
    assert (r["st"], r["late_ok"], r["short"]) == ("Present", 8, 0)


def test_missing_punch_stays_and_a_correction_recounts_the_week(w):  # noqa: F811
    allot(w, early_min=30, early_n=1)
    week(w, [("2026-12-08", "10:00"), ("2026-12-10", "10:00", "18:30")])
    assert (rec(w, "2026-12-08")["st"], rec(w, "2026-12-10")["early_ok"]) == ("Missing Punch-Out", 30)
    w.do(4, "reg.create", d="2026-12-08", kind="Missing Punch-Out", req_out="18:40", reason="The device was offline")
    w.do(3, "reg.decide", id=w.get(select(regularization))[0]["id"], ok=True)
    assert (rec(w, "2026-12-08")["early_ok"], rec(w, "2026-12-10")["early_ok"], rec(w, "2026-12-10")["st"]) == (20, 0, "Early Departure")


def test_no_notice_and_no_deduction_for_a_permitted_day(w):  # noqa: F811
    with w.engine.begin() as c:
        notify.scan(c, {})
    at("2026-12-19")
    allot(w, early_min=30, early_n=1)
    week(w, [("2026-12-16", "10:00", "19:00"), ("2026-12-17", "10:00", "18:30"), ("2026-12-18", "10:00", "18:30")], "2026-12-19 11:00:00")
    with w.engine.begin() as c:
        notify.scan(c, {})
        m = service.month(w.x(c, 2), "2026-12")
    assert [r["d"] for r in m["short"][EMP]["rows"]] == ["2026-12-18"]
    assert [n["key"] for n in w.get(select(notification)) if n["emp_id"] == EMP and "2026-12-17" in n["key"]] == []
    assert next(a for a in m["att"] if a["e"] == EMP and a["d"] == "2026-12-17")["conc"] == "Early Departure 1 of 1"


def test_simulation_counts_concessions_too(w):  # noqa: F811
    allot(w, eff="2026-11-01", **ALL)
    week(w, [("2026-12-08", "10:20", "18:30"), ("2026-12-09", "10:20", "18:30"), ("2026-12-10", "10:20", "18:30")])
    r = w.do(2, "rule.simulate", id="R-ATT-001", num=25, m="2026-12")
    assert (r["a"]["late"], r["b"]["late"]) == (1, 0)         # the first two are permitted; the third is late unless the grace covers it


def test_form_validation_and_audit(w):  # noqa: F811
    base = dict(level="Department", target="Ops", code="GEN", eff="2026-12-21")
    for bad, field in ((dict(early_on=True, early_n="1"), "early_min"), (dict(early_on=True, early_min="30"), "early_n"), (dict(early_on=True, early_min="30", early_n="8"), "early_n"),
                       (dict(early_on=True, early_min="1.5", early_n="1"), "early_min"), (dict(late_on=True, late_min="10", late_n="1"), "late_min"), (dict(late_on=True, late_min="300", late_n="1"), "late_min")):
        with pytest.raises(Refuse) as e:
            w.do(2, "shift.allocate", **base, **bad)
        assert e.value.field == field
    with pytest.raises(Forbidden):
        w.do(4, "shift.allocate", **base, **BOTH)
    w.do(2, "shift.allocate", **base, **BOTH)
    a = w.get(select(shift_alloc))[0]
    assert (a["early_min"], a["early_n"], a["late_min"], a["late_n"]) == (30, 2, 30, 2)
    assert any("Early Departure 30 min, 2 per week" in r["now"] for r in w.get(select(audit_log)))
    w.do(2, "shift.allocate", id=a["id"], **base, early_on=False, early_min="30", early_n="2")       # unticked: gone
    a = w.get(select(shift_alloc))[0]
    assert (a["early_min"], a["early_n"], a["late_n"]) == (0, 0, 0)


# ── comp off ────────────────────────────────────────────────────────────────
NY, REP = "2027-01-01", "2027-01-26"


def calendar(w, *days, mand="Mandatory"):
    with w.engine.begin() as c:
        c.execute(update(holiday_cal).where(holiday_cal.c.year == 2027).values(stage=3))
        c.execute(holiday.delete().where(holiday.c.year == 2027))
        for d, n in days:
            c.execute(insert(holiday).values(year=2027, name=n, d=d, type="National", mand=mand))


def worked(w, d, a="10:02", b="19:06", covered=None, who="4"):
    n = clock.add_days(d, 1)
    at(n)
    w.punches([(who, f"{d} {t}:00") for t in (a, b) if t], covered or f"{n} 11:00:00")
    scan(w)


def scan(w):
    with w.engine.begin() as c:
        compoff.scan(c, {})


def step(w, n, ok=True, reason=""):
    s = w.get(select(approval_step).where(approval_step.c.kind == "compoff", approval_step.c.status == "Pending"))[0]
    return w.do(n, "ap.decide", id=s["id"], ok=ok, reason=reason)


def co(w, i=EMP):
    with w.engine.connect() as c:
        return compoff.balances(c, [i])[i]


def test_worked_holiday_from_request_to_leave(w):  # noqa: F811
    calendar(w, (REP, "Republic Day"))
    worked(w, REP)
    r = w.get(select(comp_off))[0]
    assert (r["emp_id"], r["days"], r["status"], r["mins"]) == (EMP, 2, "Pending Approval", 544) and co(w)["avail"] == 0
    scan(w)
    assert len(w.get(select(comp_off))) == 1
    with w.engine.connect() as c:
        s = snapshot.build(w.x(c, 3))
    t = [t for t in s["tasks"] if t["type"] == "Comp Off Approval"]
    assert t[0]["p"] == {"open": r["id"]} and t[0]["go"] == "lv-bal"
    with pytest.raises(Forbidden):
        step(w, 4)
    assert "2 day(s) of comp off credited" in step(w, 3)
    r = w.get(select(comp_off))[0]
    assert (r["status"], r["expires"], co(w)["avail"]) == ("Approved", "2027-03-28", 2)
    assert [n["emp_id"] for n in w.get(select(notification)) if n["event"] == "Comp Off Credited"] == [EMP]
    el = w.bal()
    w.do(4, "leave.apply", type="CO", d1="2027-02-01", d2="2027-02-01", half=True, reason="Personal work")
    assert co(w)["pending"] == .5
    with pytest.raises(Refuse, match="Only 1.5"):
        w.do(4, "leave.apply", type="CO", d1="2027-02-02", d2="2027-02-03", reason="Personal work")
    w.do(3, "leave.decide", id=w.get(select(leave_app))[0]["id"], ok=True)
    assert (co(w)["used"], co(w)["avail"], co(w)["pending"]) == (.5, 1.5, 0) and w.bal() == el


def test_cancelled_comp_off_leave_gives_the_days_back(w):  # noqa: F811
    calendar(w, (REP, "Republic Day"))
    worked(w, REP)
    step(w, 3)
    w.do(4, "leave.apply", type="CO", d1="2027-02-01", d2="2027-02-02", reason="Personal work")
    a = w.get(select(leave_app))[0]["id"]
    w.do(3, "leave.decide", id=a, ok=True)
    assert co(w)["avail"] == 0
    w.do(4, "leave.cancel", id=a, reason="Plans changed")
    w.do(3, "leave.decide", id=a, ok=True)
    assert co(w)["avail"] == 2 and not w.get(select(comp_use))


def test_validity_and_earliest_expiry_first(w):  # noqa: F811
    calendar(w, (NY, "New Year"), (REP, "Republic Day"))
    worked(w, NY)
    step(w, 3)                                                # approved 2 Jan: valid until 3 Mar
    worked(w, REP)
    step(w, 3)
    with pytest.raises(Refuse, match="Only 2"):               # by April only the later credit was still valid on 28 March
        w.do(4, "leave.apply", type="CO", d1="2027-03-08", d2="2027-03-10", reason="Personal work")
    w.do(4, "leave.apply", type="CO", d1="2027-02-01", d2="2027-02-03", reason="Personal work")
    w.do(3, "leave.decide", id=w.get(select(leave_app))[0]["id"], ok=True)
    first, second = w.get(select(comp_off).order_by(comp_off.c.d))
    assert first["expires"] == "2027-03-03"
    assert {u["comp"]: u["days"] for u in w.get(select(comp_use))} == {first["id"]: 2, second["id"]: 1}
    at("2027-04-01")
    assert (co(w)["expired"], co(w)["avail"], co(w)["earned"], co(w)["used"]) == (1, 0, 4, 3)
    with pytest.raises(Refuse, match="Only 0"):
        w.do(4, "leave.apply", type="CO", d1="2027-04-05", d2="2027-04-05", reason="Personal work")


@pytest.mark.parametrize("out,days", [("18:02", 2), ("18:01", 1), ("14:32", 1), ("14:31", None), ("12:02", None)])
def test_hours_decide_the_days(w, out, days):  # noqa: F811
    calendar(w, (REP, "Republic Day"))
    worked(w, REP, "10:02", out)
    assert [r["days"] for r in w.get(select(comp_off))] == ([days] if days else [])


def test_rejected_optional_unpublished_and_before_go_live(w):  # noqa: F811
    worked(w, NY)                                             # 2027 is not published yet
    assert not w.get(select(comp_off))
    calendar(w, (REP, "Choice"), mand="Optional")
    worked(w, REP)
    assert not w.get(select(comp_off))
    calendar(w, (REP, "Republic Day"))
    scan(w)
    with pytest.raises(Refuse):
        step(w, 3, ok=False)
    step(w, 3, ok=False, reason="Not asked to work")
    scan(w)
    r = w.get(select(comp_off))
    assert [(z["status"], z["note"]) for z in r] == [("Rejected", "Not asked to work")] and co(w)["avail"] == 0
    with w.engine.begin() as c:
        c.execute(insert(holiday).values(year=2026, name="Early", d="2026-12-25", type="Festival", mand="Mandatory"))
        c.execute(update(holiday_cal).where(holiday_cal.c.year == 2026).values(stage=3))
    w.punches([("4", "2026-12-25 10:00:00"), ("4", "2026-12-25 19:00:00")], "2027-01-27 11:00:00")
    assert rec(w, "2026-12-25")["st"] == "Holiday"
    scan(w)
    assert len(w.get(select(comp_off))) == 1                  # comp off counts from 1 January 2027


def test_holiday_on_a_weekly_off_counts_once(w):  # noqa: F811
    calendar(w, ("2027-08-15", "Independence Day"))           # a Sunday
    worked(w, "2027-08-15")
    assert w.st("2027-08-15") == "Weekly Off" and [r["days"] for r in w.get(select(comp_off))] == [2]


def test_ordinary_weekly_off_gives_none(w):  # noqa: F811
    calendar(w, (REP, "Republic Day"))
    worked(w, "2027-01-24")
    assert not w.get(select(comp_off))


def test_missing_punch_waits_for_the_correction(w):  # noqa: F811
    calendar(w, (REP, "Republic Day"))
    worked(w, REP, "10:00", None)
    assert not w.get(select(comp_off))
    with pytest.raises(Refuse):                               # someone who did not come has nothing to correct
        w.do(5, "reg.create", d=REP, kind="Missing Punch-Out", req_out="19:00", reason="The device was offline")
    w.do(4, "reg.create", d=REP, kind="Missing Punch-Out", req_out="19:00", reason="The device was offline")
    w.do(3, "reg.decide", id=w.get(select(regularization))[0]["id"], ok=True)
    assert [(r["days"], r["status"]) for r in w.get(select(comp_off))] == [(2, "Pending Approval")]


def test_a_correction_changes_the_days_but_not_below_those_used(w):  # noqa: F811
    calendar(w, (REP, "Republic Day"))
    worked(w, REP, "10:00", "15:00")
    assert w.get(select(comp_off))[0]["days"] == 1
    w.do(4, "reg.create", d=REP, kind="Incorrect Punch-Out", req_out="19:00", reason="The last punch was missed")
    w.do(3, "reg.decide", id=w.get(select(regularization))[0]["id"], ok=True)
    assert w.get(select(comp_off))[0]["days"] == 2
    s = w.get(select(approval_step).where(approval_step.c.kind == "compoff"))
    assert len(s) == 1 and "2 day(s)" in s[0]["title"]


def test_director_goes_to_the_hr_head(w):  # noqa: F811
    calendar(w, (REP, "Republic Day"))
    worked(w, REP, who="1")
    s = w.get(select(approval_step).where(approval_step.c.kind == "compoff"))[0]
    assert (s["approver"], s["role"]) == ("IBI-0002", "HR Head")


def test_a_department_can_have_its_own_days(w):  # noqa: F811
    assert [(r["num"], r["status"]) for r in w.get(select(rule_version).where(rule_version.c.rule_id == "R-CMP-001"))] == [(2, "Active")]
    w.do(1, "rule.propose", id="R-CMP-001", num=3, eff="2027-01-01", scope="Department", target="Ops", reason="Operations works every holiday")
    v = w.get(select(rule_version).where(rule_version.c.rule_id == "R-CMP-001", rule_version.c.num == 3))[0]
    w.do(1, "rule.decide", version=v["id"], ok=True)
    calendar(w, (REP, "Republic Day"))
    worked(w, REP)
    assert w.get(select(comp_off))[0]["days"] == 3


def test_old_database_is_upgraded(tmp_path, w):  # noqa: F811
    with w.engine.begin() as c:                              # a database from before this release
        for t in ("comp_use", "comp_off"):
            c.execute(text(f"DROP TABLE {t}"))
        for t, cols in (("shift_alloc", ("late_min", "late_n", "early_min", "early_n")), ("attendance_day", ("late_ok", "early_ok", "conc"))):
            for k in cols:
                c.execute(text(f"ALTER TABLE {t} DROP COLUMN {k}"))
        for t, col in (("rule_version", "rule_id"), ("rule", "id")):
            c.execute(text(f"DELETE FROM {t} WHERE {col} LIKE 'R-CMP-%'"))
        c.execute(update(leave_type).where(leave_type.c.code == "CO").values(status="Draft"))
        c.execute(text("DELETE FROM notification_rule WHERE event = 'Comp Off Credited'"))
        c.execute(text("INSERT INTO shift_alloc (level, target, code, eff, till, by_id, at, timing, off_mode, off_days) VALUES ('Department','Ops','GEN','2026-12-01','','IBI-0002','','Fixed','Shift','')"))
    w.engine = open_engine(str(w.engine.url))
    with w.engine.begin() as c:
        modules.seed_missing(c)
        process(c)
    assert w.get(select(shift_alloc))[0]["late_n"] == 0
    assert w.get(select(leave_type).where(leave_type.c.code == "CO"))[0]["status"] == "Active"
    calendar(w, (REP, "Republic Day"))
    worked(w, REP)
    assert w.get(select(comp_off))[0]["days"] == 2
