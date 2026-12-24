"""Attendance concessions (24-Dec-2026): permitted minutes and weekly count for late arrival and early departure,
set on a shift allocation. Pure rules first, then the whole path through the attendance rebuild and the service."""
import pytest
from sqlalchemy import select
from test_hrintel import GEN, V, World, _clock, w  # noqa: F401,E402 — fixtures (also sets the import path)

from hrintel import clock
from hrintel.access import Refuse
from hrintel.attendance import process
from hrintel.engine import assess, compute_day, concede, week_start
from hrintel.schema import attendance_day, audit_log, shift_alloc

W1 = "2026-12-07"                                            # a Monday


def _day(d, *p):
    return compute_day(d, p, GEN, V)


def _punch(w, rows):
    return w.punches([("4", f"{d} {t}") for d, a, b in rows for t in (a, b)])


def _alloc(w, **k):
    with w.engine.begin() as c:
        c.execute(shift_alloc.insert().values(level="Employee", target="IBI-0004", code="GEN", eff="2026-12-01", by_id="IBI-0002",
                                              at="2026-12-01 10:00:00", **k))


def _days(w):
    return {r["d"]: r for r in w.get(select(attendance_day).where(attendance_day.c.emp_id == "IBI-0004"))}


# ── the rule itself ─────────────────────────────────────────────────────────
def test_covered_late_keeps_punches_and_hours():
    r = concede(_day(W1, 625, 1140), (30, 2), None, {}, W1)
    assert (r["late"], r["late_c"], r["st"], r["short"]) == (0, 25, "Present", 0)
    assert (r["in_m"], r["out_m"], r["work"], r["eff"]) == (625, 1140, 515, 515)


def test_over_duration_uses_standard_rules_and_no_count():
    used = {}
    r = concede(_day(W1, 645, 1140), (30, 1), None, used, W1)
    assert (r["late"], r["late_c"], r["st"], r["short"]) == (45, 0, "Late", 45) and not used


def test_over_frequency_uses_standard_rules():
    used = {("late", W1): 2}
    r = concede(_day(W1, 620, 1140), (30, 2), None, used, W1)
    assert (r["late"], r["late_c"], r["st"]) == (20, 0, "Late")


def test_types_are_independent_and_both_can_apply_on_one_day():
    r = concede(_day(W1, 620, 1120), (30, 1), (30, 1), {}, W1)          # 20 late, 20 early
    assert (r["late_c"], r["early_c"], r["st"], r["short"]) == (20, 20, "Present", 0)
    r = concede(_day(W1, 620, 1120), (30, 1), None, {}, W1)             # only late has a concession
    assert (r["late_c"], r["early"], r["st"], r["short"]) == (20, 20, "Early Departure", 20)


def test_arrival_inside_grace_uses_nothing():
    used = {}
    r = concede(_day(W1, 608, 1140), (30, 1), None, used, W1)
    assert (r["late"], r["late_c"], r["st"]) == (0, 0, "Present") and not used


def test_no_concession_means_standard_rules():
    a, b = _day(W1, 625, 1140), concede(_day(W1, 625, 1140), None, None, {}, W1)
    assert {k: v for k, v in b.items() if k not in ("late_c", "early_c")} == a


@pytest.mark.parametrize("p", [(), (600,), (600, 800)])
def test_absent_missing_and_half_days_are_never_covered(p):
    r = concede(_day(W1, *p), (240, 7), (240, 7), {}, W1)
    assert (r["late_c"], r["early_c"]) == (0, 0)


def test_week_reset():
    used = {}
    concede(_day(W1, 625, 1140), (30, 1), None, used, week_start(W1))
    r = concede(_day("2026-12-14", 625, 1140), (30, 1), None, used, week_start("2026-12-14"))
    assert r["late_c"] == 25


# ── through the attendance rebuild ──────────────────────────────────────────
def test_week_through_process_and_payroll(w):
    _alloc(w, late_min=30, late_n=2, early_min=30, early_n=1)
    _punch(w, [("2026-12-07", "10:25:00", "19:00:00"), ("2026-12-08", "10:20:00", "19:05:00"), ("2026-12-09", "10:15:00", "19:05:00"),
               ("2026-12-10", "10:45:00", "19:45:00"), ("2026-12-11", "10:00:00", "18:40:00"), ("2026-12-12", "10:00:00", "18:50:00"),
               ("2026-12-14", "10:20:00", "19:05:00")])
    D = _days(w)
    assert [(D[d]["st"], D[d]["late"], D[d]["late_c"], D[d]["early"], D[d]["early_c"], D[d]["short"]) for d in
            ("2026-12-07", "2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11", "2026-12-12", "2026-12-14")] == [
        ("Present", 0, 25, 0, 0, 0), ("Present", 0, 20, 0, 0, 0), ("Late", 15, 0, 0, 0, 10), ("Late", 45, 0, 0, 0, 0),
        ("Present", 0, 0, 0, 20, 0), ("Early Departure", 0, 0, 10, 0, 10), ("Present", 0, 20, 0, 0, 0)]
    a = assess([D[d] for d in sorted(D) if D[d]["d"] < "2026-12-13"], "2026-12", lambda d: V, 100)
    assert [(x["d"], x["kind"]) for x in a["rows"]] == [("2026-12-09", "Waived"), ("2026-12-12", "Fine")]   # covered days never appear


def test_rebuilding_from_midweek_gives_the_same_result(w):
    _alloc(w, late_min=30, late_n=1)
    _punch(w, [("2026-12-08", "10:20:00", "19:05:00"), ("2026-12-09", "10:20:00", "19:05:00")])
    before = _days(w)
    with w.engine.begin() as c:
        process(c, None, "2026-12-09", "2026-12-09")
    assert _days(w) == before and before["2026-12-08"]["late_c"] == 20 and before["2026-12-09"]["late"] == 20


def test_over_duration_day_does_not_use_the_count(w):
    _alloc(w, late_min=30, late_n=1)
    _punch(w, [("2026-12-07", "10:45:00", "19:45:00"), ("2026-12-08", "10:20:00", "19:05:00")])
    D = _days(w)
    assert (D["2026-12-07"]["st"], D["2026-12-08"]["st"], D["2026-12-08"]["late_c"]) == ("Late", "Present", 20)


def test_most_specific_allocation_sets_each_type(w):
    with w.engine.begin() as c:
        c.execute(shift_alloc.insert().values(level="Organization", target="", code="GEN", eff="2026-12-01", by_id="IBI-0002",
                                              at="2026-12-01 10:00:00", late_min=15, late_n=1, early_min=15, early_n=1))
    _alloc(w, late_min=40, late_n=3)                       # the employee's own allocation sets Late only
    _punch(w, [("2026-12-07", "10:35:00", "19:00:00"), ("2026-12-08", "10:00:00", "18:50:00")])
    D = _days(w)
    assert D["2026-12-07"]["late_c"] == 35 and D["2026-12-08"]["early_c"] == 10      # late from the employee, early from the organization


# ── the Shift Allocation screen's action ────────────────────────────────────
def test_allocate_with_concessions_edit_and_history(w):
    w.do(2, "shift.allocate", level="Employee", target="IBI-0004", code="GEN", eff="2026-12-21", late_on=True, late_min="30", late_n="2")
    a = w.get(select(shift_alloc))[0]
    assert (a["late_min"], a["late_n"], a["early_min"], a["early_n"]) == (30, 2, None, None)
    w.do(2, "shift.allocate", id=a["id"], level="Employee", target="IBI-0004", code="GEN", eff="2026-12-21", late_on=True, late_min="45", late_n="3",
         early_on=True, early_min="20", early_n="1")                                             # not started: edited in place
    rows = w.get(select(shift_alloc))
    assert len(rows) == 1 and (rows[0]["late_min"], rows[0]["early_min"], rows[0]["early_n"]) == (45, 20, 1)
    w.do(2, "shift.allocate", id=a["id"], level="Employee", target="IBI-0004", code="GEN", eff="2026-12-21")     # cleared: standard rules
    assert w.get(select(shift_alloc))[0]["late_min"] is None
    assert any("concessions" in (r["now"] or "") for r in w.get(select(audit_log)))


def test_started_allocation_change_keeps_history(w):
    _alloc(w, late_min=30, late_n=2)
    old = w.get(select(shift_alloc))[0]
    w.do(2, "shift.allocate", id=old["id"], level="Employee", target="IBI-0004", code="GEN", eff="2026-12-17", late_on=True, late_min="20", late_n="1")
    rows = w.get(select(shift_alloc).order_by(shift_alloc.c.id))
    assert (rows[0]["till"], rows[0]["late_min"], rows[1]["eff"], rows[1]["late_min"], rows[1]["late_n"]) == ("2026-12-16", 30, "2026-12-17", 20, 1)


@pytest.mark.parametrize("kw", [dict(late_min="0", late_n="1"), dict(late_min="30", late_n="8"), dict(late_min="x", late_n="1"), dict(late_min="241", late_n="1"), dict(late_min="30", late_n="")])
def test_bad_numbers_are_refused(w, kw):
    with pytest.raises(Refuse):
        w.do(2, "shift.allocate", level="Employee", target="IBI-0004", code="GEN", eff="2026-12-21", late_on=True, **kw)
