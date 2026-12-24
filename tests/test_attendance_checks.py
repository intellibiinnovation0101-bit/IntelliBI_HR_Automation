"""Attendance load hardening (24-Dec-2026): re-created source rows, superseded copies, row-count check, stale source,
failure/recovery alerts, early failures. Offline: fake source, CSV sink, fake mail sender - nothing is e-mailed."""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import test_attendance_loader as base  # noqa: E402  (also sets sys.path for common/ and hr_data_collection/)
from attendance_loader import AttendanceLoader, LoadState, TableSpec  # noqa: E402
from load_alerts import Alerter  # noqa: E402

AH = ["AttendanceLogId", "EmployeeId", "AttendanceDate", "Status"]


class CountingSource(base.FakeSource):
    def row_count(self, table):
        return len(self.tables[table][1])


def d(day, month=12):
    return dt.datetime(2026, month, day)


def spec(**kw):
    x = dict(source="dbo.AttendanceLogs", target="AttendanceLogs", mode="incremental", watermark_column="AttendanceDate",
             key_columns=["EmployeeId", "AttendanceDate"], overlap_days=35, dedupe_superseded=True, reconcile=True,
             stale_after_days=2)
    x.update(kw)
    return TableSpec.from_dict(x)


def make(tmp_path, rows):
    src = CountingSource({"dbo.AttendanceLogs": (AH, rows)})
    sink = base.CsvSink(tmp_path / "drive")
    state = LoadState(str(tmp_path / "state.json"))
    ticks = iter(f"2026-12-24 10:00:{i:02d}" for i in range(99))
    return src, sink, state, AttendanceLoader(src, sink, state, ["01 Raw Data", "SQL"], base.LOG, now=lambda: next(ticks))


def grid(tmp_path, name="AttendanceLogs"):
    return base.read_csv(tmp_path / f"drive/01 Raw Data/SQL/{name}.csv")


def test_recreated_ids_do_not_duplicate_with_employee_date_key(tmp_path):
    rows = [[1, "E1", d(10), "P"], [2, "E2", d(10), "P"]]
    src, sink, state, loader = make(tmp_path, rows)
    loader.run([spec()])
    # the attendance software regenerates the same days with new ids
    rows[:] = [[101, "E1", d(10), "P"], [102, "E2", d(10), "A"], [103, "E1", d(11), "P"]]
    res = loader.run([spec()])[0]
    assert res.inserted == 1 and res.updated == 2
    g = grid(tmp_path)
    assert len(g) == 4                                  # header + 3 distinct (employee, date) pairs, no duplicates
    assert res.status == "OK"


def test_old_duplicates_move_to_superseded_tab_and_history_is_kept(tmp_path):
    rows = [[1, "E1", d(10), "P"], [2, "E2", d(10), "P"]]
    src, sink, state, loader = make(tmp_path, rows)
    # the old key (id) had already produced duplicates in the sheet: simulate by loading with the id key first
    loader.run([spec(key_columns=["AttendanceLogId"], dedupe_superseded=False, reconcile=False)])
    rows[:] = [[11, "E1", d(10), "P"], [12, "E2", d(10), "P"], [13, "E1", d(11), "P"]]
    loader.run([spec(key_columns=["AttendanceLogId"], dedupe_superseded=False, reconcile=False)])
    assert len(grid(tmp_path)) == 6                     # 2 old + 3 new + header: duplicates, as in production
    # new loader instance with the corrected key and the clean-up on
    state2 = LoadState(str(tmp_path / "state.json"))
    l2 = AttendanceLoader(src, base.CsvSink(tmp_path / "drive"), state2, ["01 Raw Data", "SQL"], base.LOG, now=lambda: "2026-12-24 12:00:00")
    res = l2.run([spec()])[0]
    g = grid(tmp_path)
    assert res.removed == 2 and len(g) == 4
    kept_ids = sorted(r[0] for r in g[1:])
    assert kept_ids == ["11", "12", "13"]                # the newest copy of each pair stays
    sup = grid(tmp_path, "AttendanceLogs - Superseded")
    assert sorted(r[0] for r in sup[1:]) == ["1", "2"] and sup[0][-1] == "_Removed At"
    assert "moved to tab 'Superseded'" in res.error and res.status == "OK"
    # a later run is quiet: nothing more to remove, nothing re-added
    res = l2.run([spec()])[0]
    assert res.removed == 0 and len(grid(tmp_path)) == 4 and len(grid(tmp_path, "AttendanceLogs - Superseded")) == 3


def test_reconcile_warns_when_drive_has_fewer_rows_than_sql(tmp_path):
    rows = [[1, "E1", d(10), "P"], [2, "E2", d(10), "P"]]
    src, sink, state, loader = make(tmp_path, rows)
    loader.run([spec()])
    # a row older than the overlap window appears in the source (never re-read by the watermark)
    rows.append([3, "E3", d(1, 10), "P"])
    res = loader.run([spec()])[0]
    assert res.status == "WARNING" and "1 missing" in res.error


def test_reconcile_is_quiet_when_counts_match(tmp_path):
    rows = [[1, "E1", d(10), "P"], [2, "E2", d(10), "P"]]
    src, sink, state, loader = make(tmp_path, rows)
    loader.run([spec()])
    assert loader.run([spec()])[0].status == "OK"


def test_freshness_flags_a_source_that_stopped_delivering(tmp_path):
    rows = [[1, "E1", d(10), "P"]]
    src, sink, state, loader = make(tmp_path, rows)
    s = spec()
    res = loader.run([s])
    assert loader.freshness([s], res, dt.date(2026, 12, 11)) == []        # 1 day old: fine
    out = loader.freshness([s], res, dt.date(2026, 12, 24))
    assert out and out[0]["target"] == "AttendanceLogs" and out[0]["age_days"] == 14
    assert loader.freshness([spec(stale_after_days=0)], res, dt.date(2026, 12, 24)) == []   # switched off


# ── alerts ─────────────────────────────────────────────────────────────────
class Clock:
    def __init__(self):
        self.t = dt.datetime(2026, 12, 24, 9, 20)

    def __call__(self):
        return self.t


def alerter(tmp_path, sent, clock):
    return Alerter(str(tmp_path / "alerts.json"), lambda s, b: sent.append((s, b)), now=clock, repeat_hours=24, machine="PC1")


def test_alert_sequence_failure_repeat_change_recovery(tmp_path):
    sent, clock = [], Clock()
    a = alerter(tmp_path, sent, clock)
    assert a.evaluate("r1", [], []) == "clean" and not sent
    assert a.evaluate("r2", ["DeviceLogs: ODBC timeout"], []) == "sent-failed" and len(sent) == 1
    assert "FAILED" in sent[0][0] and "ODBC timeout" in sent[0][1]
    clock.t += dt.timedelta(hours=1)
    assert a.evaluate("r3", ["DeviceLogs: ODBC timeout"], []) == "reminder-suppressed" and len(sent) == 1
    clock.t += dt.timedelta(hours=1)
    assert a.evaluate("r4", ["DeviceLogs: another error"], []) == "sent-failed" and len(sent) == 2   # a new problem
    clock.t += dt.timedelta(hours=25)
    assert a.evaluate("r5", ["DeviceLogs: another error"], []) == "sent-failed" and len(sent) == 3   # 24 h reminder
    clock.t += dt.timedelta(hours=1)
    assert a.evaluate("r6", [], []) == "sent-recovered" and "recovered" in sent[-1][0]
    assert a.evaluate("r7", [], []) == "clean" and len(sent) == 4


def test_warning_alert_and_state_survives_restart(tmp_path):
    sent, clock = [], Clock()
    assert alerter(tmp_path, sent, clock).evaluate("r1", [], ["AttendanceLogs: no new data since 2026-12-11"]) == "sent-warning"
    clock.t += dt.timedelta(hours=2)
    # a new process (new Alerter) still knows it already told the user
    assert alerter(tmp_path, sent, clock).evaluate("r2", [], ["AttendanceLogs: no new data since 2026-12-11"]) == "reminder-suppressed"
    assert len(sent) == 1 and "needs a look" in sent[0][0]


def test_damaged_alert_state_only_costs_one_extra_mail(tmp_path):
    (tmp_path / "alerts.json").write_text("{not json", encoding="utf-8")
    sent = []
    assert alerter(tmp_path, sent, Clock()).evaluate("r1", ["x"], []) == "sent-failed" and len(sent) == 1


# ── the script: early failures, lock, exit code ───────────────────────────
class ScriptSource:
    """Stands in for SqlSource inside pyAttendanceSqlLoad.main()."""
    fail_connect = False
    rows = [[1, "E1", dt.datetime(2026, 12, 10), "P"]]

    def __init__(self, cfg=None):
        pass

    def connect(self):
        if ScriptSource.fail_connect:
            raise RuntimeError("Login timeout expired")

    def server_info(self):
        return dict(server="SQL1", version="16", edition="Std", database="etimetracklite1", driver="ODBC 18")

    def close(self):
        pass

    def match_tables(self, p):
        return ["dbo.AttendanceLogs"]

    def stream(self, table, columns=None, where_col="", where_from=None, strict=False, order_by=""):
        return list(AH), iter([list(r) for r in ScriptSource.rows])

    def row_count(self, table):
        return len(ScriptSource.rows)


@pytest.fixture
def script(monkeypatch, tmp_path):
    import paths
    import pyAttendanceSqlLoad as m
    for n, folder in (("CACHE_DIR", "cache"), ("LOGS_DIR", "logs")):
        monkeypatch.setattr(paths, n, tmp_path / folder)
        (tmp_path / folder).mkdir()
    sent = []
    clock = Clock()
    ScriptSource.fail_connect = False
    ScriptSource.rows = [[1, "E1", dt.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0), "P"]]
    monkeypatch.setattr(m, "SqlSource", ScriptSource)
    monkeypatch.setattr(m, "GoogleSink", lambda **kw: base.CsvSink(tmp_path / "drive"))
    monkeypatch.setenv("GOOGLE_SERVICE_ACCOUNT_FILE", "x.json")
    al = Alerter(str(tmp_path / "cache" / "alerts.json"), lambda s, b: sent.append((s, b)), now=clock, machine="PC1")
    monkeypatch.setattr(m, "_alerter", lambda run_id: al)
    return m, sent, tmp_path, clock


def runlog_rows(tmp_path):
    f = tmp_path / "drive/06 Logs/HR Attendance Load Log.csv"
    return base.read_csv(f) if f.exists() else []


def test_sql_unreachable_is_logged_alerted_and_recovers(script):
    m, sent, tmp, clock = script
    ScriptSource.fail_connect = True
    assert m.main(["--tables", "AttendanceLogs"]) == 1
    rows = runlog_rows(tmp)
    assert any("(whole run)" in r for r in rows)
    assert any(r[12] == "FAILED" and "Login timeout" in r[13] for r in rows[1:])
    assert len(sent) == 1 and "FAILED" in sent[0][0] and "Login timeout" in sent[0][1]
    assert not (tmp / "cache" / "attendance_load.done").exists()
    clock.t += dt.timedelta(hours=1)
    assert m.main(["--tables", "AttendanceLogs"]) == 1 and len(sent) == 1        # same problem: no second mail
    ScriptSource.fail_connect = False
    clock.t += dt.timedelta(hours=1)
    assert m.main(["--tables", "AttendanceLogs"]) == 0
    assert len(sent) == 2 and "recovered" in sent[1][0]
    assert (tmp / "cache" / "attendance_load.done").exists()


def test_drive_sign_in_failure_is_alerted_even_though_no_log_can_be_written(script, monkeypatch):
    m, sent, tmp, clock = script

    def boom(**kw):
        raise RuntimeError("invalid_grant: account disabled")
    monkeypatch.setattr(m, "GoogleSink", boom)
    assert m.main(["--tables", "AttendanceLogs"]) == 1
    assert len(sent) == 1 and "invalid_grant" in sent[0][1] and runlog_rows(tmp) == []


def test_stale_source_is_a_warning_not_a_failure(script):
    m, sent, tmp, clock = script
    ScriptSource.rows = [[1, "E1", dt.datetime.now() - dt.timedelta(days=9), "P"]]
    assert m.main(["--tables", "AttendanceLogs"]) == 0                           # exit 0: the load itself worked
    assert (tmp / "cache" / "attendance_load.done").exists()
    assert len(sent) == 1 and "needs a look" in sent[0][0] and "No new data since" in sent[0][1]
    assert any(r[12] == "WARNING" for r in runlog_rows(tmp)[1:])


def test_stuck_lock_alerts_but_a_normal_overlap_stays_quiet(script):
    import os, time
    m, sent, tmp, clock = script
    lock = tmp / "cache" / "pyAttendanceSqlLoad.lock"
    lock.write_text("1")
    with pytest.raises(SystemExit):
        m.main(["--tables", "AttendanceLogs"])
    assert sent == []                                                            # 0 minutes old: another run is working
    old = time.time() - 2 * 3600
    os.utime(lock, (old, old))
    with pytest.raises(SystemExit):
        m.main(["--tables", "AttendanceLogs"])
    assert len(sent) == 1 and "in progress" in sent[0][1] and "120 minutes" in sent[0][1]


def test_only_failed_counts_as_failure_in_the_script_source():
    src = (ROOT / "hr_data_collection/pyAttendanceSqlLoad.py").read_text(encoding="utf-8")
    assert 'failed = [r for r in results if r.status == "FAILED"]' in src
