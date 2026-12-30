"""Out of office for chat (30-Dec-2026): approved leave today + no punch-in 30 minutes after the person's own shift start. Offline, like test_hrintel.py."""
import datetime as dt
import threading

from sqlalchemy import insert, select, update

from test_hrintel import World, _clock, srv, w  # noqa: F401 — fixtures
from hrintel import chat_away, clock
from hrintel.attendance import get_setting, put_setting
from hrintel.schema import chat_away as tbl, employee, holiday, holiday_cal, leave_app

WED = "2026-12-16"                                     # the test clock's day; the standard shift is 10:00 - 19:00, so the check starts at 10:30


def leave(w, emp="IBI-0004", d1=WED, d2="2026-12-18", status="Approved", half=False):
    with w.engine.begin() as c:
        c.execute(insert(leave_app).values(id="L-" + emp + d1, emp_id=emp, type="CL", d1=d1, d2=d2, half=half, days=1, reason="private reason", status=status))


def away(w, hh, mm, day=(2026, 12, 16)):
    clock.set_now(dt.datetime(*day, hh, mm))
    with w.engine.begin() as c:
        return {r["emp_id"]: r["until"] for r in chat_away.compute(c)}


def test_on_leave_without_a_punch_is_away_only_after_shift_start_plus_30_and_known_punches(w):
    leave(w)
    w.punches([("1", "2026-12-16 08:00:00")], "2026-12-16 10:20:00")
    assert away(w, 10, 20) == {}                                                   # before 10:30: too early to say
    w.punches([("1", "2026-12-16 08:01:00")], "2026-12-16 10:29:00")
    assert away(w, 10, 29) == {}
    assert away(w, 10, 45) == {}                                                   # the clock says 10:45 but punches are known only up to 10:29: not guessed
    w.punches([("1", "2026-12-16 08:02:00")], "2026-12-16 10:40:00")
    assert away(w, 10, 45) == {"IBI-0004": "2026-12-18"}                           # away until the last day of the leave


def test_a_punch_in_clears_it_and_people_without_leave_never_show(w):
    leave(w)
    w.punches([("1", "2026-12-16 08:00:00")], "2026-12-16 10:40:00")
    assert away(w, 10, 45) == {"IBI-0004": "2026-12-18"}
    w.punches([("4", "2026-12-16 10:50:00")], "2026-12-16 11:00:00")               # he came in after all
    assert away(w, 11, 0) == {}
    leave(w, emp="IBI-0005")                                                       # someone else on leave, no punch
    assert away(w, 11, 0) == {"IBI-0005": "2026-12-18"}                            # the one with a punch and the ones with no leave are not listed


def test_not_linked_weekly_off_and_holiday_are_never_guessed(w):
    leave(w)
    w.punches([("1", "2026-12-16 08:00:00")], "2026-12-16 11:00:00")
    assert "IBI-0004" in away(w, 11, 0)
    with w.engine.begin() as c:
        c.execute(update(employee).where(employee.c.id == "IBI-0004").values(bio=""))
    assert away(w, 11, 0) == {}                                                    # not linked to the punch device
    with w.engine.begin() as c:
        c.execute(update(employee).where(employee.c.id == "IBI-0004").values(bio="4"))
        c.execute(update(holiday_cal).where(holiday_cal.c.year == 2026).values(stage=3))
        c.execute(insert(holiday).values(year=2026, name="Festival", d=WED, type="National", mand="Mandatory"))
    assert away(w, 11, 0) == {}                                                    # a published holiday: nobody is expected
    with w.engine.begin() as c:
        c.execute(update(holiday).values(d="2026-12-25"))
        c.execute(insert(leave_app).values(id="L-SUN", emp_id="IBI-0005", type="CL", d1="2026-12-20", d2="2026-12-20", half=False, days=1, reason="", status="Approved"))
    w.punches([("1", "2026-12-20 08:00:00")], "2026-12-20 11:00:00")
    assert away(w, 11, 0, day=(2026, 12, 20)) == {}                                # Sunday: weekly off


def test_only_approved_leave_counts_unless_pending_is_switched_on_and_half_day_counts(w):
    w.punches([("1", "2026-12-16 08:00:00")], "2026-12-16 11:00:00")
    leave(w, status="Pending")
    leave(w, emp="IBI-0005", status="Rejected")
    leave(w, emp="IBI-0003", status="Cancelled")
    assert away(w, 11, 0) == {}
    with w.engine.begin() as c:
        put_setting(c, "chat_away_pending", "1")
    assert away(w, 11, 0) == {"IBI-0004": "2026-12-18"}                            # one setting, the Director's choice
    with w.engine.begin() as c:
        put_setting(c, "chat_away_pending", "0")
        c.execute(update(leave_app).where(leave_app.c.emp_id == "IBI-0004").values(status="Approved", half=True, d2=WED))
    assert away(w, 11, 0) == {"IBI-0004": WED}                                     # half day: the same rule


def test_refresh_replaces_the_table_and_marks_the_time(w):
    leave(w)
    w.punches([("1", "2026-12-16 08:00:00")], "2026-12-16 11:00:00")
    clock.set_now(dt.datetime(2026, 12, 16, 11, 0))
    lock = threading.RLock()
    assert chat_away.refresh(w.engine, lock) == 1 and [r["emp_id"] for r in w.get(select(tbl))] == ["IBI-0004"]
    with w.engine.connect() as c:
        assert get_setting(c, chat_away.MARK, "") == "2026-12-16 11:00:00"
    w.punches([("4", "2026-12-16 11:00:00")], "2026-12-16 11:05:00")
    clock.set_now(dt.datetime(2026, 12, 16, 11, 5))
    assert chat_away.refresh(w.engine, lock) == 0 and w.get(select(tbl)) == []     # he punched in: the row is gone
