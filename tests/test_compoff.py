"""Compensatory Off for work on a designated holiday (24-Dec-2026)."""
import pytest
from sqlalchemy import select, update
from test_hrintel import World, _clock, w  # noqa: F401,E402 — fixtures (also sets the import path)

from hrintel import notify, snapshot  # noqa: E402
from hrintel.access import Forbidden, Refuse  # noqa: E402
from hrintel.attendance import process  # noqa: E402
from hrintel.schema import comp_off, holiday, holiday_cal, leave_app, notification, regularization, rule_version, rule  # noqa: E402
from hrintel import compoff  # noqa: E402

HOL = "2026-12-10"                                            # a Thursday, in the past of the test clock (16 Dec)


@pytest.fixture
def hw(w):
    with w.engine.begin() as c:
        c.execute(holiday.insert().values(year=2026, name="Test Holiday", d=HOL, type="Company", mand="Mandatory"))
        c.execute(holiday_cal.update().where(holiday_cal.c.year == 2026).values(stage=3))
    return w


def _claims(w):
    return w.get(select(comp_off).order_by(comp_off.c.id))


def test_rules_and_leave_type_arrive_active(w):
    from hrintel.schema import leave_type
    vals = {r["key"]: (v["num"], v["status"]) for r, v in [(r, v) for r in w.get(select(rule)) for v in w.get(select(rule_version).where(rule_version.c.rule_id == r["id"]))] if r["key"].startswith("compOff")}
    assert vals == {"compOffDays": (1.5, "Active"), "compOffMin": (270, "Active"), "compOffApproval": (1, "Active"), "compOffExpiry": (0, "Active")}
    assert w.get(select(leave_type).where(leave_type.c.code == "CO"))[0]["status"] == "Active"


def test_work_on_a_holiday_creates_one_pending_claim(hw):
    hw.punches([("4", f"{HOL} 10:00:00"), ("4", f"{HOL} 19:05:00")])
    c1 = _claims(hw)
    assert [(r["emp_id"], r["d"], r["days"], r["status"], r["approver"]) for r in c1] == [("IBI-0004", HOL, 1.5, "Pending", "IBI-0003")]
    for _ in range(2):                                         # a rebuild never credits twice
        with hw.engine.begin() as c:
            process(c, None, "2026-12-01", "2026-12-16")
    assert len(_claims(hw)) == 1 and hw.st(HOL) == "Holiday"


def test_short_or_incomplete_work_earns_nothing(hw):
    hw.punches([("4", f"{HOL} 10:00:00"), ("4", f"{HOL} 12:00:00"), ("5", f"{HOL} 10:00:00")])     # 120 minutes; a single punch
    assert _claims(hw) == []


def test_approval_credits_the_balance_and_nobody_approves_their_own(hw):
    hw.punches([("4", f"{HOL} 10:00:00"), ("4", f"{HOL} 19:05:00")])
    cid = _claims(hw)[0]["id"]
    with pytest.raises(Forbidden):
        hw.do(4, "co.decide", id=cid, ok=True)
    assert "1.5 day(s)" in hw.do(3, "co.decide", id=cid, ok=True)
    with hw.engine.connect() as c:
        assert compoff.balances(c, ["IBI-0004"])["IBI-0004"] == dict(earned=1.5, used=0, pending=0, expired=0, avail=1.5)
    with pytest.raises(Refuse):
        hw.do(3, "co.decide", id=cid, ok=True)                 # decided once


def test_rejection_credits_nothing_and_needs_a_reason(hw):
    hw.punches([("4", f"{HOL} 10:00:00"), ("4", f"{HOL} 19:05:00")])
    cid = _claims(hw)[0]["id"]
    with pytest.raises(Refuse):
        hw.do(3, "co.decide", id=cid, ok=False)
    hw.do(3, "co.decide", id=cid, ok=False, reason="Not authorised")
    with hw.engine.connect() as c:
        assert compoff.balances(c, ["IBI-0004"])["IBI-0004"]["avail"] == 0
    with hw.engine.begin() as c:
        process(c, None, "2026-12-01", "2026-12-16")
    assert _claims(hw)[0]["status"] == "Rejected"              # a rebuild does not reopen a rejected claim


def test_use_through_leave_type_co(hw):
    hw.punches([("4", f"{HOL} 10:00:00"), ("4", f"{HOL} 19:05:00")])
    with pytest.raises(Refuse, match="available"):
        hw.do(4, "leave.apply", type="CO", d1="2026-12-17", d2="2026-12-17", reason="Rest day")      # nothing earned yet
    hw.do(3, "co.decide", id=_claims(hw)[0]["id"], ok=True)
    with pytest.raises(Refuse, match="1.5"):
        hw.do(4, "leave.apply", type="CO", d1="2026-12-17", d2="2026-12-18", reason="Two days off")  # 2 > 1.5
    hw.do(4, "leave.apply", type="CO", d1="2026-12-17", d2="2026-12-17", reason="Rest day")
    lv = hw.get(select(leave_app))[0]
    with hw.engine.connect() as c:
        assert compoff.balances(c, ["IBI-0004"])["IBI-0004"]["pending"] == 1
    hw.do(3, "leave.decide", id=lv["id"], ok=True)
    with hw.engine.connect() as c:
        b = compoff.balances(c, ["IBI-0004"])["IBI-0004"]
    assert (b["used"], b["avail"]) == (1, 0.5) and hw.bal()["avail"] == 5          # Earned Leave is not touched
    hw.do(4, "leave.apply", type="CO", d1="2026-12-18", d2="2026-12-18", half=True, reason="Half day")  # 0.5 left


def test_regularization_withdraws_a_pending_claim_and_flags_a_credited_one(hw):
    hw.punches([("4", f"{HOL} 10:00:00"), ("4", f"{HOL} 19:05:00"), ("5", f"{HOL} 10:00:00"), ("5", f"{HOL} 19:05:00")])
    a, b = _claims(hw)
    hw.do(1, "co.decide", id=b["id"], ok=True)                 # IBI-0005 reports to the Director
    with hw.engine.begin() as c:
        for emp in ("IBI-0004", "IBI-0005"):
            c.execute(regularization.insert().values(id=f"RG-{emp[-1]}", emp_id=emp, d=HOL, kind="Incorrect Punch-Out", req_in=None, req_out=720, reason="Corrected record",
                                                     status="Approved", on=HOL, approver="IBI-0003", decided_by="IBI-0003", decided_at=f"{HOL} 20:00:00", decision_note=""))
        process(c, None, HOL, HOL)
    r = {x["emp_id"]: x for x in _claims(hw)}
    assert (r["IBI-0004"]["status"], r["IBI-0005"]["status"]) == ("Withdrawn", "Credited") and r["IBI-0005"]["flag"].startswith("Punches changed")


def test_automatic_credit_when_approval_is_switched_off(hw):
    with hw.engine.begin() as c:
        rid = c.execute(select(rule.c.id).where(rule.c.key == "compOffApproval")).scalar()
        c.execute(update(rule_version).where(rule_version.c.rule_id == rid).values(num=0))
    hw.punches([("4", f"{HOL} 10:00:00"), ("4", f"{HOL} 19:05:00")])
    assert [(r["status"], r["approver"]) for r in _claims(hw)] == [("Credited", "")]
    with hw.engine.connect() as c:
        assert compoff.balances(c, ["IBI-0004"])["IBI-0004"]["avail"] == 1.5


def test_expiry_rule_lapses_unused_credit(hw):
    hw.punches([("4", f"{HOL} 10:00:00"), ("4", f"{HOL} 19:05:00")])
    hw.do(3, "co.decide", id=_claims(hw)[0]["id"], ok=True)
    with hw.engine.begin() as c:
        rid = c.execute(select(rule.c.id).where(rule.c.key == "compOffExpiry")).scalar()
        c.execute(update(rule_version).where(rule_version.c.rule_id == rid).values(num=5))
        c.execute(update(comp_off).values(decided_at="2026-12-01 10:00:00"))
    with hw.engine.connect() as c:
        b = compoff.balances(c, ["IBI-0004"])["IBI-0004"]
    assert (b["avail"], b["expired"]) == (0, 1.5)


def test_notices_tasks_and_screens_data(hw):
    hw.punches([("4", f"{HOL} 10:00:00"), ("4", f"{HOL} 19:05:00")])
    with hw.engine.begin() as c:
        notify.scan(c, {"email_mode": "log"})
    assert "Compensatory Off Awaiting Approval" in {n["event"] for n in hw.get(select(notification))}
    with hw.engine.begin() as c:
        out = snapshot.build(hw.x(c, 3))
    assert [(r["id"], r["can"]) for r in out["co"]] == [("CO-0001", True)] and out["coBal"]["IBI-0004"]["avail"] == 0
    assert any(t["type"] == "Compensatory Off Approval" for t in out["tasks"])
    hw.do(3, "co.decide", id="CO-0001", ok=True)
    with hw.engine.begin() as c:
        notify.scan(c, {"email_mode": "log"})
    assert "Compensatory Off Credited" in {n["event"] for n in hw.get(select(notification))}
