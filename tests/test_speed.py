"""HRIntel speed work (29-Dec-2026): what is remembered is never out of date. Offline, like test_hrintel.py."""
import gzip
import json
import random
import sqlite3

from sqlalchemy import insert, select, update
from test_hrintel import H, WEEK, World, _clock, srv, w  # noqa: F401 — fixtures
from hrintel import clock, memo, service, snapshot
from hrintel.rules import Rules
from hrintel.schema import attendance_day, employee, employee_salary, rule, rule_version, setting


def test_a_request_sees_its_own_change_at_once(w):
    w.punches(WEEK)
    with w.engine.begin() as c:
        before = service.month_rows(c, "2026-12")["IBI-0004"]
        assert service.month_rows(c, "2026-12")["IBI-0004"] == before and memo.of(c)        # answered from the memo
        c.execute(update(attendance_day).where(attendance_day.c.emp_id == "IBI-0004", attendance_day.c.d == "2026-12-07").values(short=77))
        assert not memo.of(c)                                                              # emptied by the change
        assert [r["short"] for r in service.month_rows(c, "2026-12")["IBI-0004"] if r["d"] == "2026-12-07"] == [77]
        e = dict(c.execute(select(employee).where(employee.c.id == "IBI-0004")).mappings().one())
        rate = service.hourly_rate(c, e, "2026-12", Rules(c))
        c.execute(insert(employee_salary).values(emp_id="IBI-0004", eff="2026-12-01", ctc=rate * 12 * 270 * 2, reason="Raise"))
        assert service.hourly_rate(c, e, "2026-12", Rules(c)) != rate


def test_a_rollback_and_the_next_request_start_empty(w):
    w.punches(WEEK)
    with w.engine.connect() as c:
        tr = c.begin()
        c.execute(update(attendance_day).where(attendance_day.c.emp_id == "IBI-0004").values(short=5))
        assert service.month_rows(c, "2026-12")["IBI-0004"][0]["short"] == 5
        tr.rollback()
        assert service.month_rows(c, "2026-12")["IBI-0004"][0]["short"] != 5
    with w.engine.connect() as c:
        assert not memo.of(c)


def test_callers_get_their_own_copy(w):
    w.punches(WEEK)
    with w.engine.connect() as c:
        a = service.month_rows(c, "2026-12")
        a["IBI-0004"][0]["short"] = 999
        a["IBI-0004"].clear()
        assert service.month_rows(c, "2026-12")["IBI-0004"][0]["short"] != 999
        assert list(service.month_rows(c, "2026-12", "IBI-0004")) == ["IBI-0004"]


def test_rule_values_are_the_same_as_working_each_one_out(w):
    """Scoped versions, a version that ends, a draft: the shared answer equals value() for every key, person and date."""
    with w.engine.begin() as c:
        rid, key = c.execute(select(rule.c.id, rule.c.key).where(rule.c.key == "tolMin")).one()
        for scope, target, num, eff, till, status, prio in (("Department", "Ops", 7, "2026-03-01", "2026-06-30", "Superseded", 10), ("Employee", "IBI-0004", 3, "2026-05-15", "", "Active", 10),
                                                           ("Designation", "Y", 9, "2026-01-10", "", "Active", 20), ("Branch", "Pune", 4, "2026-02-01", "2026-02-28", "Active", 10),
                                                           ("Organization", "", 11, "2027-01-01", "", "Draft", 10)):
            c.execute(insert(rule_version).values(rule_id=rid, ver=9, scope=scope, target=target, num=num, text="", prio=prio, eff=eff, till=till, status=status, reason="t", by_id="IBI-0002", at=clock.stamp()))
        c.execute(update(employee).where(employee.c.id == "IBI-0005").values(desig="Y", branch="Pune"))
    with w.engine.connect() as c:
        R, people = Rules(c), [dict(r) for r in c.execute(select(employee)).mappings()] + [None, {}, {"id": "IBI-0004"}]
        rnd = random.Random(7)
        days = ["2026-02-01", "2026-02-28", "2026-03-01", "2026-05-14", "2026-05-15", "2026-06-30", "2026-07-01", "2026-12-31", "2027-01-01", "2025-01-01"]
        days += [clock.add_days("2025-12-20", rnd.randrange(450)) for _ in range(60)]
        for d in days:
            for e in people:
                assert R.values(d, e) == {k: R.value(k, d, e) for k in R.by_key}, (d, e and e.get("id"))
        assert {R.values("2026-05-20", p)["tolMin"] for p in people if p and p.get("id") in ("IBI-0004", "IBI-0005", "IBI-0003")} == {3.0, 9.0, 7.0}


def test_snapshot_is_kept_only_while_nothing_changed(srv, monkeypatch):
    monkeypatch.setattr(memo, "VERIFY", False)                                             # this test counts the calculations itself
    c, h = srv("dir"), srv.app.state.h
    one = c.get("/api/snap")
    built = []
    real, snapshot.build = snapshot.build, lambda x: built.append(1) or real(x)
    try:
        assert c.get("/api/snap").content == one.content and not built                     # nothing changed: not worked out again
        srv("hr").post("/api/do/cfg.time", json=dict(time12=True))                         # somebody else changes something
        two = c.get("/api/snap")
        assert built and two.json()["cfg"]["time12"] is True and one.json()["cfg"]["time12"] is False
        built.clear()
        raw = sqlite3.connect(h.engine.url.database)                                       # a change from outside the application
        raw.execute("UPDATE setting SET v='' WHERE k='time12'")
        raw.commit()
        raw.close()
        assert c.get("/api/snap").json()["cfg"]["time12"] is False and built
        built.clear()
        clock.set_now(clock.now().replace(day=17))                                         # the next day
        assert c.get("/api/snap").json()["today"] == "2026-12-17" and built
    finally:
        snapshot.build = real


def test_each_person_gets_their_own_snapshot_and_a_save_brings_the_new_one(srv):
    d, e = srv("dir"), srv("emp")
    assert d.get("/api/snap").json()["me"] == "IBI-0001" and e.get("/api/snap").json()["me"] == "IBI-0004"
    assert "audit" in d.get("/api/snap").json() and "audit" not in e.get("/api/snap").json()
    r = e.post("/api/do/leave.apply", json=dict(type="EL", d1="2026-12-21", d2="2026-12-21", reason="Family function"))
    assert r.status_code == 200 and [x["d1"] for x in r.json()["snap"]["leaves"]] == ["2026-12-21"]
    assert r.json()["snap"] == e.get("/api/snap").json()
    assert [x["d1"] for x in d.get("/api/snap").json()["leaves"]] == ["2026-12-21"]         # the Director's kept copy was not used


def test_compressed_only_for_a_browser_that_accepts_it(srv):
    c = srv("dir")
    plain = c.get("/api/snap", headers={"Accept-Encoding": "identity"})
    assert "content-encoding" not in plain.headers and plain.headers["content-type"] == "application/json"
    packed = c.get("/api/snap", headers={"Accept-Encoding": "gzip"})
    assert packed.headers.get("content-encoding") == "gzip" and packed.json() == plain.json()
    assert int(packed.headers["content-length"]) < len(plain.content) / 3
    assert plain.content == json.dumps(plain.json(), ensure_ascii=False, separators=(",", ":")).encode()
    small = c.get("/api/ledger?id=IBI-0001", headers={"Accept-Encoding": "gzip"})
    assert "content-encoding" not in small.headers


def test_nothing_is_remembered_for_an_engine_that_was_not_prepared(tmp_path):
    from sqlalchemy import create_engine
    eng = create_engine(f"sqlite:///{(tmp_path / 'plain.db').as_posix()}")
    with eng.connect() as c:
        assert memo.get(c, "k", lambda: 1) == 1 and memo.get(c, "k", lambda: 2) == 2
    assert memo.Version(create_engine("sqlite://")).now() is None


def test_checked_mode_finds_nothing_out_of_date(srv, monkeypatch):
    monkeypatch.setattr(memo, "VERIFY", True)
    d, hr = srv("dir"), srv("hr")
    for _ in range(2):
        assert d.get("/api/snap").status_code == 200 and hr.get("/api/snap").status_code == 200
    assert hr.post("/api/do/policy.ack", json={}).status_code == 200
    assert d.get("/api/snap").status_code == 200 and d.get("/api/att?month=2026-11").status_code == 200
