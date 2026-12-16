"""Offline tests for the SQL Server -> Drive attendance load (no SQL Server, no Google needed)."""
from __future__ import annotations

import csv
import datetime as dt
import decimal
import logging
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "common"))
sys.path.insert(0, str(ROOT / "hr_data_collection"))

from attendance_loader import AttendanceLoader, LoadState, TableSpec  # noqa: E402
from drive_sink import CsvSink, col_letter  # noqa: E402
from sql_source import build_connection_string, pick_driver, quote_ident, to_cell  # noqa: E402

LOG = logging.getLogger("test")


class FakeSource:
    """Mimics SqlSource.stream / match_tables over in-memory tables, with the same WHERE semantics."""

    def __init__(self, tables):
        self.tables = tables            # name -> (header, rows)
        self.queries = []

    def match_tables(self, pattern):
        import fnmatch
        pat = pattern.replace("%", "*").lower()
        pat = pat if "." in pat else "dbo." + pat
        return sorted(t for t in self.tables if fnmatch.fnmatchcase(t.lower(), pat))

    def stream(self, table, columns=None, where_col="", where_from=None, strict=False, order_by=""):
        header, rows = self.tables[table]
        self.queries.append((table, where_col, where_from, strict))
        out = rows
        if where_col and where_from is not None:
            i = header.index(where_col)
            out = [r for r in rows if (r[i] > where_from if strict else r[i] >= where_from)]
        return list(header), iter([list(r) for r in out])


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.reader(fh))


def make(tmp_path, tables, specs, clock=None):
    src = FakeSource(tables)
    sink = CsvSink(tmp_path / "drive")
    state = LoadState(str(tmp_path / "state.json"))
    ticks = iter(clock or [f"2026-12-16 10:00:{i:02d}" for i in range(60)])
    loader = AttendanceLoader(src, sink, state, ["01 Raw Data", "SQL Server Attendance"], LOG, now=lambda: next(ticks))
    return src, sink, state, loader


def LOGS_SPEC(**kw):
    d = dict(source="dbo.DeviceLogs", target="DeviceLogs", mode="incremental", watermark_column="LogDate",
             key_columns=["DeviceLogId"], overlap_days=1)
    d.update(kw)
    return TableSpec.from_dict(d)


H = ["DeviceLogId", "UserId", "LogDate", "Direction"]


def t(day, hh=9):
    return dt.datetime(2026, 12, day, hh, 0, 0)


def test_first_run_is_full_then_incremental_upserts(tmp_path):
    rows = [[1, "0012", t(10), "in"], [2, "0012", t(10, 18), "out"], [3, "0044", t(11), "in"]]
    tables = {"dbo.DeviceLogs": (H, rows)}
    src, sink, state, loader = make(tmp_path, tables, None)
    res = loader.run([LOGS_SPEC()])
    assert [r.mode for r in res] == ["full"] and res[0].inserted == 3
    f = tmp_path / "drive/01 Raw Data/SQL Server Attendance/DeviceLogs.csv"
    grid = read_csv(f)
    assert grid[0] == H + ["_Source Table", "_Row Hash", "_Loaded At"]
    assert grid[1][1] == "0012"                       # leading zeros kept (text, RAW)
    assert grid[1][2] == "2026-12-10 09:00:00"
    assert state.data["sources"]["dbo.devicelogs"]["watermark"] == "2026-12-11 09:00:00"

    # next day: one new punch, one corrected row inside the overlap window, one untouched
    rows.append([4, "0044", t(12), "in"])
    rows[2] = [3, "0044", t(11), "out"]
    res = loader.run([LOGS_SPEC()])
    r = res[0]
    assert r.mode == "incremental" and (r.inserted, r.updated) == (1, 1)
    # watermark minus overlap_days(1) = 10-Dec 09:00 -> rows 1..4 re-read; 1 and 2 unchanged
    assert r.unchanged == 2 and r.rows_read == 4
    assert src.queries[-1][2] == dt.datetime(2026, 12, 10, 9, 0, 0)
    grid = read_csv(f)
    assert len(grid) == 5                              # no duplicate of row 3
    assert [g[0] for g in grid[1:]] == ["1", "2", "3", "4"]
    assert grid[3][3] == "out"


def test_new_loader_instance_reads_index_from_target(tmp_path):
    rows = [[1, "A", t(10), "in"]]
    tables = {"dbo.DeviceLogs": (H, rows)}
    _, sink, state, loader = make(tmp_path, tables, None)
    loader.run([LOGS_SPEC()])
    rows.append([2, "A", t(10, 18), "out"])
    # a fresh process (state reloaded from disk) must still upsert, not duplicate
    src2 = FakeSource(tables)
    loader2 = AttendanceLoader(src2, sink, LoadState(str(tmp_path / "state.json")),
                               ["01 Raw Data", "SQL Server Attendance"], LOG)
    res = loader2.run([LOGS_SPEC()])
    assert (res[0].inserted, res[0].unchanged) == (1, 1)
    assert len(read_csv(tmp_path / "drive/01 Raw Data/SQL Server Attendance/DeviceLogs.csv")) == 3


def test_force_full_rewrites_without_duplicates(tmp_path):
    tables = {"dbo.DeviceLogs": (H, [[1, "A", t(10), "in"], [2, "B", t(10), "in"]])}
    _, sink, state, loader = make(tmp_path, tables, None)
    loader.run([LOGS_SPEC()])
    loader.force_full = True
    res = loader.run([LOGS_SPEC()])
    assert res[0].mode == "full"
    assert len(read_csv(tmp_path / "drive/01 Raw Data/SQL Server Attendance/DeviceLogs.csv")) == 3


def test_wildcard_monthly_tables_into_one_target_partitioned_by_year(tmp_path):
    tables = {
        "dbo.DeviceLogs_12_2025": (H, [[1, "A", dt.datetime(2025, 12, 31, 9), "in"]]),
        "dbo.DeviceLogs_1_2026": (H, [[1, "A", dt.datetime(2026, 1, 2, 9), "in"],
                                      [2, "B", dt.datetime(2026, 1, 2, 9), "in"]]),
        "dbo.Employees": (["EmployeeId", "Name"], [[1, "x"]]),
    }
    _, sink, state, loader = make(tmp_path, tables, None)
    spec = LOGS_SPEC(source="dbo.DeviceLogs_*", partition_by_year="LogDate")
    res = loader.run([spec])
    assert {r.source for r in res} == {"dbo.DeviceLogs_12_2025", "dbo.DeviceLogs_1_2026"}
    base = tmp_path / "drive/01 Raw Data/SQL Server Attendance/DeviceLogs"
    assert len(read_csv(base / "DeviceLogs 2025.csv")) == 2
    g26 = read_csv(base / "DeviceLogs 2026.csv")
    assert len(g26) == 3 and g26[1][4] == "dbo.DeviceLogs_1_2026"
    # same DeviceLogId in two monthly tables is two rows (key includes the source table)
    tables["dbo.DeviceLogs_1_2026"][1].append([3, "C", dt.datetime(2026, 1, 3, 9), "in"])
    res = loader.run([spec])
    assert sum(r.inserted for r in res) == 1
    assert len(read_csv(base / "DeviceLogs 2026.csv")) == 4


def test_new_monthly_table_after_full_load_is_loaded_incrementally(tmp_path):
    tables = {"dbo.DeviceLogs_11_2026": (H, [[1, "A", t(1), "in"]])}
    _, sink, state, loader = make(tmp_path, tables, None)
    spec = LOGS_SPEC(source="dbo.DeviceLogs_*")
    loader.run([spec])
    tables["dbo.DeviceLogs_12_2026"] = (H, [[1, "A", t(2), "in"]])
    res = loader.run([spec])
    assert all(r.mode == "incremental" for r in res)
    assert len(read_csv(tmp_path / "drive/01 Raw Data/SQL Server Attendance/DeviceLogs.csv")) == 3


def test_snapshot_rewrites_every_run(tmp_path):
    rows = [[1, "Asha"], [2, "Ravi"]]
    tables = {"dbo.Employees": (["EmployeeId", "Name"], rows)}
    _, sink, state, loader = make(tmp_path, tables, None)
    spec = TableSpec.from_dict({"source": "dbo.Employees", "mode": "snapshot"})
    loader.run([spec])
    rows.pop()
    rows[0][1] = "Asha K"
    loader.run([spec])
    grid = read_csv(tmp_path / "drive/01 Raw Data/SQL Server Attendance/Employees.csv")
    assert len(grid) == 2 and grid[1][1] == "Asha K"


def test_new_source_column_is_added_at_the_end(tmp_path):
    tables = {"dbo.DeviceLogs": (H, [[1, "A", t(10), "in"]])}
    _, sink, state, loader = make(tmp_path, tables, None)
    loader.run([LOGS_SPEC()])
    tables["dbo.DeviceLogs"] = (H + ["DeviceId"], [[1, "A", t(10), "in", 7], [2, "A", t(11), "out", 7]])
    loader.run([LOGS_SPEC()])
    grid = read_csv(tmp_path / "drive/01 Raw Data/SQL Server Attendance/DeviceLogs.csv")
    assert grid[0][:5] == H + ["DeviceId"]
    assert grid[0][-3:] == ["_Source Table", "_Row Hash", "_Loaded At"]
    hdr = grid[0]
    last = dict(zip(hdr, grid[-1]))
    assert last["DeviceId"] == "7" and last["DeviceLogId"] == "2"


def test_one_failing_table_does_not_stop_the_others(tmp_path):
    tables = {"dbo.Employees": (["EmployeeId"], [[1]])}
    _, sink, state, loader = make(tmp_path, tables, None)
    res = loader.run([LOGS_SPEC(source="dbo.Missing_*"),
                      TableSpec.from_dict({"source": "dbo.Employees", "mode": "snapshot"})])
    assert [r.status for r in res] == ["FAILED", "OK"]


def test_incremental_only_refuses_a_first_full_load(tmp_path):
    tables = {"dbo.DeviceLogs": (H, [[1, "A", t(10), "in"]])}
    _, sink, state, loader = make(tmp_path, tables, None)
    loader.incremental_only = True
    assert loader.run([LOGS_SPEC()])[0].status == "FAILED"


def test_integer_watermark_is_strict(tmp_path):
    tables = {"dbo.DeviceLogs": (H, [[1, "A", t(10), "in"], [2, "A", t(10), "in"]])}
    src, sink, state, loader = make(tmp_path, tables, None)
    spec = LOGS_SPEC(watermark_column="DeviceLogId")
    loader.run([spec])
    tables["dbo.DeviceLogs"][1].append([3, "A", t(11), "in"])
    res = loader.run([spec])
    assert src.queries[-1][2:] == (2, True)
    assert (res[0].rows_read, res[0].inserted) == (1, 1)


# ── small helpers ──────────────────────────────────────────────────────────
def test_to_cell():
    assert to_cell(None) == ""
    assert to_cell(dt.datetime(2026, 1, 2, 3, 4, 5)) == "2026-01-02 03:04:05"
    assert to_cell(dt.date(2026, 1, 2)) == "2026-01-02"
    assert to_cell(decimal.Decimal("8.50")) == "8.5"
    assert to_cell(True) == "1"
    assert to_cell(b"\x01\xff") == "0x01ff"


def test_quote_ident_rejects_injection():
    assert quote_ident("dbo.DeviceLogs_1_2026") == "[dbo].[DeviceLogs_1_2026]"
    with pytest.raises(ValueError):
        quote_ident("dbo.x]; DROP TABLE y--")


def test_connection_string_and_driver():
    assert pick_driver(["SQL Server", "ODBC Driver 17 for SQL Server"]) == "ODBC Driver 17 for SQL Server"
    assert pick_driver(["SQL Server"]) == "SQL Server"
    cs = build_connection_string({"server": "DESKTOP-X", "database": "att", "auth": "sql"}, "SQL Server", "sa", "p}w;d")
    assert "UID=sa" in cs and "PWD={p}}w;d}" in cs and "DATABASE=att" in cs
    assert "Trusted_Connection=yes" in build_connection_string({"auth": "windows"}, "SQL Server")
    assert "TrustServerCertificate=yes" in build_connection_string({"auth": "windows"}, "ODBC Driver 18 for SQL Server")
    with pytest.raises(RuntimeError):
        build_connection_string({"auth": "sql"}, "SQL Server", "", "")


def test_col_letter():
    assert [col_letter(n) for n in (1, 26, 27, 52, 703)] == ["A", "Z", "AA", "AZ", "AAA"]


def test_discovery_suggestion():
    import pySqlDiscover as d
    cols = [{"name": "DeviceLogId", "type": "int", "identity": True}, {"name": "LogDate", "type": "datetime", "identity": False}]
    s = d.suggest("dbo.DeviceLogs_12_2026", cols, ["DeviceLogId"], 300_000)
    assert s["mode"] == "incremental" and s["watermark_column"] == "LogDate"
    assert s["target"] == "DeviceLogs" and s["partition_by_year"] == "LogDate"
    s = d.suggest("dbo.Departments", [{"name": "DepartmentId", "type": "int", "identity": True}], ["DepartmentId"], 12)
    assert s["mode"] == "snapshot"


def test_old_drivers_get_no_application_intent():
    for d in ("SQL Server", "SQL Server Native Client 10.0"):
        assert "ApplicationIntent" not in build_connection_string({"auth": "windows"}, d)
    assert "ApplicationIntent=ReadOnly" in build_connection_string({"auth": "windows"}, "ODBC Driver 17 for SQL Server")


def test_binary_and_excluded_columns_are_never_read(tmp_path):
    class Src(FakeSource):
        def columns(self, table):
            return [{"name": "Id", "type": "int"}, {"name": "Name", "type": "nvarchar"},
                    {"name": "Photo", "type": "image"}, {"name": "LoginPassword", "type": "nvarchar"}]

        def stream(self, table, columns=None, *a, **k):
            self.asked = columns
            hdr = ["Id", "Name", "Photo", "LoginPassword"]
            idx = [hdr.index(c) for c in columns]
            return list(columns), iter([[r[i] for i in idx] for r in [[1, "A", b"\x00", "secret"]]])

    src = Src({})
    sink = CsvSink(tmp_path / "d")
    loader = AttendanceLoader(src, sink, LoadState(str(tmp_path / "s.json")), ["x"], LOG)
    spec = TableSpec.from_dict({"source": "dbo.Employees", "mode": "snapshot", "exclude_columns": ["loginpassword"]})
    assert loader.run([spec])[0].status == "OK"
    assert src.asked == ["Id", "Name"]
    assert "secret" not in (tmp_path / "d/x/Employees.csv").read_text()
