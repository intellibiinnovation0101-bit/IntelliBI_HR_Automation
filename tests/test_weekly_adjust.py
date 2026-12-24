"""Weekly hours adjustment (24-Dec-2026): hours worked above the day's requirement are used on LATER days of the same week
against a late arrival, an early departure or both. Set on a shift allocation. Pure rules first, then the whole path through
the attendance rebuild, the allocation levels and the service."""
import pytest
from sqlalchemy import select
from test_hrintel import GEN, V, World, _clock, w  # noqa: F401,E402 — fixtures (also sets the import path)

from hrintel.access import Refuse
from hrintel.attendance import process
from hrintel.engine import adjust_week, assess, compute_day, concede, week_start
from hrintel.schema import attendance_day, audit_log, shift_alloc

MON = "2026-12-07"
DAYS = ["2026-12-07", "2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11", "2026-12-12"]
FULL = 540
HM = lambda h, m=0: h * 60 + m  # noqa: E731


def _week(spans, v=V, limit=0, ok=True, conc=None):
    """spans: (in, out) minutes per day Monday.. -> finished records (concessions, then the adjustment)."""
    out, used = [], {}
    for d, (i, o) in zip(DAYS, spans):
        r = dict(compute_day(d, [i, o], GEN, v), d=d)
        r = concede(r, conc[0] if conc else None, conc[1] if conc else None, used, MON)
        out.append(r)
    t = adjust_week([(r, int(v["hoursPerDay"] * 60), limit, ok) for r in out])
    return out, t


EXAMPLE = [(HM(10), HM(20)), (HM(10), HM(20)), (HM(10), HM(20, 30)), (HM(12), HM(17, 30)), (HM(10), HM(19)), (HM(10), HM(19))]


# ── the rule itself ───────────────────────────────────────────────────────
def test_the_example_week_is_fully_covered():
    rs, t = _week(EXAMPLE)
    assert t == dict(earned=210, used=210, balance=0)
    assert [r["earn"] for r in rs] == [60, 60, 90, 0, 0, 0]
    d4 = rs[3]
    assert (d4["st"], d4["adj"], d4["short"], d4["late"], d4["early"], d4["late_a"], d4["early_a"]) == ("Present", 210, 0, 0, 0, 120, 90)
    assert (d4["in_m"], d4["out_m"], d4["work"], d4["eff"]) == (HM(12), HM(17, 30), 330, 330)          # punches and hours untouched
    assert assess(rs, "2026-12", lambda d: V, 100)["rows"] == []


def test_without_the_adjustment_the_same_week_is_penalised():
    out = [dict(compute_day(d, [i, o], GEN, V), d=d) for d, (i, o) in zip(DAYS, EXAMPLE)]
    a = assess(out, "2026-12", lambda d: V, 100)
    assert [(x["d"], x["kind"], x["hrs"]) for x in a["rows"]] == [("2026-12-10", "Hourly", 4)]


def test_use_can_be_spread_over_several_days():
    rs, t = _week([EXAMPLE[0], EXAMPLE[1], EXAMPLE[2], (HM(12), HM(19)), (HM(10), HM(17, 30)), EXAMPLE[5]])
    assert [r["adj"] for r in rs] == [0, 0, 0, 120, 90, 0] and t["balance"] == 0 and all(r["st"] == "Present" for r in rs)


def test_partly_covered_day_keeps_the_standard_rules_for_the_rest():
    rs, t = _week([EXAMPLE[0], EXAMPLE[1], EXAMPLE[2], (HM(12), HM(16, 30)), EXAMPLE[4], EXAMPLE[5]])   # 4 h 30 short, 3 h 30 balance
    d4 = rs[3]
    assert (d4["adj"], d4["short"], d4["st"], d4["late_a"]) == (210, 60, "Late", 0) and t["balance"] == 0
    a = assess(rs, "2026-12", lambda d: V, 100)
    assert [(x["kind"], x["hrs"]) for x in a["rows"]] == [("Hourly", 1)]


def test_hours_earned_later_never_reverse_an_earlier_shortfall():
    rs, t = _week([(HM(10), HM(15)), EXAMPLE[4], EXAMPLE[4], (HM(10), HM(23)), EXAMPLE[4], EXAMPLE[4]])
    assert (rs[0]["adj"], rs[0]["short"], rs[0]["st"]) == (0, 240, "Early Departure") and t == dict(earned=240, used=0, balance=240)


def test_balance_does_not_carry_to_the_next_week():
    first, _ = _week(EXAMPLE[:3] + [EXAMPLE[4]] * 3)
    r = compute_day("2026-12-14", [HM(12), HM(19)], GEN, V)
    adjust_week([(r, FULL, 0, True)])
    assert (r["adj"], r["short"], r["st"]) == (0, 120, "Late")


def test_below_the_half_day_limit_stays_half_day_and_balance_is_kept():
    rs, t = _week([(HM(10), HM(21))] * 3 + [(HM(10), HM(13)), (HM(10), HM(17)), (HM(10), HM(19))])
    assert (rs[3]["st"], rs[3]["adj"], rs[3]["short"]) == ("Half Day", 0, 360)
    assert rs[4]["adj"] == 120 and rs[4]["st"] == "Present" and t["balance"] == 240      # later days still use what is left


def test_the_half_day_limit_is_read_from_the_rule_not_fixed():
    low = dict(V, halfDayBelow=120)                     # HR configures a lower limit: 3 h worked is no longer a Half Day
    rs, t = _week([(HM(10), HM(21))] * 3 + [(HM(10), HM(13)), (HM(10), HM(19)), (HM(10), HM(19))], v=low)
    assert (rs[3]["st"], rs[3]["adj"], rs[3]["short"]) == ("Present", 360, 0)
    high = dict(V, halfDayBelow=400)                    # and a higher one makes 5 h 30 a Half Day
    rs, _ = _week(EXAMPLE, v=high)
    assert (rs[3]["st"], rs[3]["adj"]) == ("Half Day", 0)


def test_daily_limit_and_switch_off():
    rs, t = _week(EXAMPLE, limit=120)
    assert (rs[3]["adj"], rs[3]["short"], rs[3]["st"], t["balance"]) == (120, 90, "Late", 90)
    rs, t = _week(EXAMPLE, limit=None)
    assert t == dict(earned=0, used=0, balance=0) and rs[3]["st"] == "Late" and rs[3]["earn"] == 0


def test_unsettled_days_neither_earn_nor_use():
    rs, t = _week(EXAMPLE, ok=False)
    assert t == dict(earned=0, used=0, balance=0) and rs[3]["short"] == 210


def test_holiday_weekly_off_leave_and_absent_neither_earn_nor_use():
    items = [compute_day(DAYS[0], [HM(10), HM(21)], GEN, V),
             compute_day(DAYS[1], [HM(10), HM(21)], GEN, V, "Diwali"),
             compute_day("2026-12-13", [HM(10), HM(21)], GEN, V),                  # Sunday: weekly off, work earns nothing
             compute_day(DAYS[2], [], GEN, V),
             compute_day(DAYS[3], [HM(10), HM(16)], GEN, V, leave=dict(id="L1", half=True))]
    t = adjust_week([(r, FULL, 0, True) for r in items])
    assert [r["st"] for r in items] == ["Present", "Holiday", "Weekly Off", "Absent", "Half Day"]
    assert t["earned"] == 120 and t["used"] == 0 and [r["earn"] for r in items] == [120, 0, 0, 0, 0]


def test_concession_first_then_adjustment_on_what_is_left_no_double_use():
    spans = [EXAMPLE[0], EXAMPLE[1], (HM(10, 30), HM(19)), (HM(12), HM(19)), EXAMPLE[4], EXAMPLE[5]]
    rs, t = _week(spans, conc=((30, 1), None))
    assert (rs[2]["late_c"], rs[2]["adj"], rs[2]["st"]) == (30, 0, "Present")              # the concession took Day 3
    assert (rs[3]["adj"], rs[3]["late_a"], rs[3]["late_c"]) == (120, 120, 0) and t["balance"] == 0


# ── through the attendance rebuild and the allocation levels ────────────────
def _punch(w, rows):
    return w.punches([("4", f"{d} {t}") for d, a, b in rows for t in (a, b)])


EX = [("2026-12-07", "10:00:00", "20:00:00"), ("2026-12-08", "10:00:00", "20:00:00"), ("2026-12-09", "10:00:00", "20:30:00"),
      ("2026-12-10", "12:00:00", "17:30:00"), ("2026-12-11", "10:00:00", "19:00:00"), ("2026-12-12", "10:00:00", "19:00:00")]


def _alloc(w, level="Employee", target="IBI-0004", eff="2026-12-01", till="", **k):
    with w.engine.begin() as c:
        c.execute(shift_alloc.insert().values(level=level, target=target, code="GEN", eff=eff, till=till or "", by_id="IBI-0002",
                                              at="2026-12-01 10:00:00", **k))


def _days(w):
    return {r["d"]: r for r in w.get(select(attendance_day).where(attendance_day.c.emp_id == "IBI-0004"))}


def test_employee_allocation_through_process(w):
    _alloc(w, wadj=1)
    _punch(w, EX)
    D = _days(w)
    assert (D["2026-12-10"]["st"], D["2026-12-10"]["adj"], D["2026-12-10"]["short"], D["2026-12-10"]["late_a"]) == ("Present", 210, 0, 120)
    assert [D[d]["earn"] for d in DAYS[:3]] == [60, 60, 90]
    assert (D["2026-12-10"]["in_m"], D["2026-12-10"]["out_m"], D["2026-12-10"]["work"]) == (720, 1050, 330)


def test_not_set_changes_nothing(w):
    _alloc(w, late_min=30, late_n=1)                 # an allocation that only sets a concession
    _punch(w, EX)
    D = _days(w)
    assert (D["2026-12-10"]["st"], D["2026-12-10"]["short"], D["2026-12-10"]["adj"], D["2026-12-07"]["earn"]) == ("Late", 210, 0, 0)


@pytest.mark.parametrize("level,target", [("Organization", ""), ("Department", "Ops"), ("Designation", "X")])
def test_every_allocation_level_applies(w, level, target):
    _alloc(w, level=level, target=target, wadj=1)
    _punch(w, EX)
    assert _days(w)["2026-12-10"]["adj"] == 210


def test_off_at_a_narrower_level_beats_on_at_a_wider_one(w):
    _alloc(w, level="Organization", target="", wadj=1)
    _alloc(w, level="Employee", target="IBI-0004", wadj=0)
    _punch(w, EX)
    assert (_days(w)["2026-12-10"]["st"], _days(w)["2026-12-10"]["adj"]) == ("Late", 0)


def test_a_shift_only_allocation_does_not_override_the_setting(w):
    _alloc(w, level="Organization", target="", wadj=1)
    _alloc(w, level="Employee", target="IBI-0004")               # sets nothing about the adjustment
    _punch(w, EX)
    assert _days(w)["2026-12-10"]["adj"] == 210


def test_effective_dates_are_respected(w):
    _alloc(w, wadj=1, eff="2026-12-09")              # starts Wednesday: Monday and Tuesday earned nothing for it
    _punch(w, EX)
    D = _days(w)
    assert [D[d]["earn"] for d in DAYS[:3]] == [0, 0, 90] and (D["2026-12-10"]["adj"], D["2026-12-10"]["short"]) == (90, 120)
    w2 = D["2026-12-10"]
    assert w2["st"] == "Late"


def test_ended_allocation_stops_applying(w):
    _alloc(w, wadj=1, till="2026-12-09")
    _punch(w, EX)
    assert _days(w)["2026-12-10"]["adj"] == 0


def test_daily_limit_on_the_allocation(w):
    _alloc(w, wadj=1, wadj_max=120)
    _punch(w, EX)
    D = _days(w)["2026-12-10"]
    assert (D["adj"], D["short"]) == (120, 90)


def test_rebuilding_from_midweek_gives_the_same_result(w):
    _alloc(w, wadj=1)
    _punch(w, EX)
    before = _days(w)
    with w.engine.begin() as c:
        process(c, None, "2026-12-10", "2026-12-10")
    assert _days(w) == before


def test_a_regularization_of_an_earlier_day_rebuilds_the_week_in_order(w):
    _alloc(w, wadj=1)
    _punch(w, [("2026-12-07", "10:00:00", "20:00:00"), ("2026-12-08", "12:00:00", "19:00:00")])
    D = _days(w)
    assert (D["2026-12-08"]["adj"], D["2026-12-08"]["st"]) == (60, "Late")
    _punch(w, [("2026-12-07", "10:00:00", "21:00:00")])          # the earlier day turns out to have run an hour longer
    D = _days(w)
    assert (D["2026-12-07"]["earn"], D["2026-12-08"]["adj"], D["2026-12-08"]["short"]) == (120, 120, 0)


# ── the Shift Allocation action ─────────────────────────────────────────────
def test_allocate_on_off_not_set_and_limit(w):
    w.do(2, "shift.allocate", level="Employee", target="IBI-0004", code="GEN", eff="2026-12-21", wadj="on", wadj_max="90")
    a = w.get(select(shift_alloc))[0]
    assert (a["wadj"], a["wadj_max"]) == (1, 90)
    w.do(2, "shift.allocate", id=a["id"], level="Employee", target="IBI-0004", code="GEN", eff="2026-12-21", wadj="off", wadj_max="90")
    a = w.get(select(shift_alloc))[0]
    assert (a["wadj"], a["wadj_max"]) == (0, None)                 # a limit only means something when On
    w.do(2, "shift.allocate", id=a["id"], level="Employee", target="IBI-0004", code="GEN", eff="2026-12-21", wadj="")
    assert w.get(select(shift_alloc))[0]["wadj"] is None
    assert any("weekly adjustment" in (r["now"] or "") for r in w.get(select(audit_log)))


@pytest.mark.parametrize("mx", ["0", "1441", "x", "-5"])
def test_bad_limit_is_refused(w, mx):
    with pytest.raises(Refuse):
        w.do(2, "shift.allocate", level="Employee", target="IBI-0004", code="GEN", eff="2026-12-21", wadj="on", wadj_max=mx)


def test_month_data_carries_earned_and_adjusted_minutes(w):
    from hrintel import service
    _alloc(w, wadj=1)
    _punch(w, EX)
    with w.engine.begin() as c:
        m = service.month(w.x(c, 4), "2026-12")
    r = {o["d"]: o for o in m["att"] if o["e"] == "IBI-0004"}
    assert (r["2026-12-09"]["ern"], r["2026-12-10"]["adj"], r["2026-12-10"]["lad"]) == (90, 210, 120)


def test_the_simulator_applies_the_same_week_steps(w):
    _alloc(w, wadj=1, eff="2026-11-01")
    w.punches([("4", f"{d} {t}") for d, a, b in [("2026-11-09", "10:00:00", "20:00:00"), ("2026-11-10", "12:00:00", "19:00:00")] for t in (a, b)],
              "2026-12-16 11:00:00")
    stored = {r["d"]: r for r in w.get(select(attendance_day).where(attendance_day.c.emp_id == "IBI-0004"))}
    assert (stored["2026-11-10"]["adj"], stored["2026-11-10"]["short"]) == (60, 60)
    r = w.do(2, "rule.simulate", id="R-ATT-001", num=20, m="2026-11")
    assert r["a"]["hrs"] == 1                                       # 2 h short, 1 h covered by the balance, 1 h deducted
