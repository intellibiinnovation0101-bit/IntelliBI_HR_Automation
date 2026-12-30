"""29-Dec-2026: an employee sees their own attendance deductions from the first day of the month (payroll.own_month).
The figures are the payroll calculation for that one person; nobody receives another person's lines."""
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "common"), str(ROOT / "hrintel_app")]
from hrintel import payroll  # noqa: E402
from hrintel.access import Ctx  # noqa: E402
from hrintel.server import create  # noqa: E402

MONTHS = ["2026-12", "2026-11", "2026-10", "2026-09"]


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    return create({"demo": True, "email_mode": "log", "attendance_source": "none", "database_url": ""}, tmp_path_factory.mktemp("hr"), worker=False)


def _as(app, emp):
    c = TestClient(app, headers={"x-hrintel": "1"}, raise_server_exceptions=False)
    c.cookies.set(app.state.h.cookie, app.state.h.keys.token(emp))
    return c


def _own(app, emp, ym):
    snap = _as(app, emp).get("/api/snap").json()
    got = {m["m"]: m.get("ded") for m in snap["data"]}
    return got[ym] if ym in got else _as(app, emp).get("/api/att?month=" + ym).json().get("ded")


def test_estimate_equals_payroll_for_everyone_and_every_month(app):
    h = app.state.h
    with h.engine.connect() as c:
        emps = [r[0] for r in c.execute(text("select emp_id from app_user where active"))]
        fin = dict(c.execute(text("select * from employee where id='IBI-0004'")).mappings().first())
        x = Ctx(c, fin, ["Finance Head"])
        ref = {(z["e"], ym): z for ym in MONTHS for z in payroll.compute(x, ym) + payroll.compute(x, ym, final=True)}
        locked = {ym for ym, st in c.execute(text("select ym, stage from payroll_run")) if st >= 7}
    seen = 0
    for e in emps:
        for ym in MONTHS:
            d, z = _own(app, e, ym), ref.get((e, ym))
            if not d or not d["paid"]:
                assert not (z and z.get("gross")) or d is not None, (e, ym)
                continue
            seen += 1
            assert d["final"] == (ym in locked), (e, ym)
            assert d["ok"], (e, ym)                                        # the date lines add up to the payroll figure
            if not d["final"]:
                assert (d["unpaid"], d["ded"], d["fine"], d["unpaidAmt"]) == (z["lop"], z["ded"], z["fine"], z["gross"] - z["earned"]), (e, ym)
            assert d["total"] == d["unpaidAmt"] + d["ded"] + d["fine"]
            assert abs(sum(r["amt"] or 0 for r in d["lines"]) - d["total"]) <= 1.5, (e, ym)
            assert abs(sum(r.get("days", 0) for r in d["lines"]) - d["unpaid"]) < .01, (e, ym)
            assert len({(r["d"], r["cat"]) for r in d["lines"]}) == len(d["lines"]), (e, ym)       # no day is listed twice for the same reason
            half = {r["d"] for r in d["lines"] if r["cat"] == "Half Day"}
            assert not [r for r in d["lines"] if r["cat"] == "Hourly Deduction" and r["d"] in half], (e, ym)   # a half day is not charged by the hour as well
    assert seen > 40


def test_only_the_own_record_goes_out(app):
    for who in ("IBI-0006", "IBI-0001", "IBI-0004"):                       # a manager, the Director, Finance: still only their own lines
        snap = _as(app, who).get("/api/snap").json()
        gross = next(e for e in snap["emp"] if e["id"] == who).get("ctc")
        for m in snap["data"]:
            assert set(m) == {"m", "att", "short", "ded"}
            if m["ded"] and m["ded"]["paid"]:
                assert m["ded"]["gross"] == round(gross / 12)
    mine = _as(app, "IBI-0008").get("/api/att?month=2026-11").json()["ded"]
    other = _as(app, "IBI-0008").get("/api/att?month=2026-11&id=IBI-0006&emp=IBI-0006&e=IBI-0006").json()["ded"]
    assert mine == other                                                   # an employee ID in the request is ignored
    assert _as(app, "").get("/api/att?month=2026-11").status_code == 401


def test_pending_request_marks_the_line_and_approval_removes_it(app):
    emp = "IBI-0008"
    d = _own(app, emp, "2026-12")
    line = next(r for r in d["lines"] if r["cat"].startswith("Missing"))
    assert line["pend"] and line["days"] == .5 and not d["final"]          # the sample has a pending regularization for that date
    before = d["total"]
    snap = _as(app, emp).get("/api/snap").json()
    reg = next(r for r in snap["regs"] if r["e"] == emp and r["d"] == line["d"] and r["status"] == "Pending")
    r = _as(app, reg["approver"]).post("/api/do/reg.decide", json={"id": reg["id"], "ok": True, "note": "ok"})
    assert r.status_code == 200, r.text
    after = _own(app, emp, "2026-12")
    assert not [x for x in after["lines"] if x["d"] == line["d"] and x.get("days")] and after["total"] < before


def test_no_salary_means_days_and_hours_without_amounts(app):
    h = app.state.h
    with h.engine.begin() as c:
        c.execute(text("delete from employee_salary where emp_id='IBI-0010'"))
    d = _own(app, "IBI-0010", "2026-11")
    assert d and d["paid"] is False and "gross" not in d and "total" not in d
    assert all(r["amt"] in (None, 0) or r["cat"] == "Shortfall Fine" for r in d["lines"])
