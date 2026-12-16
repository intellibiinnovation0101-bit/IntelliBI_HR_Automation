"""GoogleSink against an in-memory fake of the Drive v3 / Sheets v4 clients (the calls it makes, nothing more)."""
from __future__ import annotations

import datetime as dt
import logging
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "common"))

from attendance_loader import AttendanceLoader, LoadState, TableSpec  # noqa: E402
from drive_sink import GoogleSink  # noqa: E402
from test_attendance_loader import FakeSource, H  # noqa: E402


class Req:
    def __init__(self, fn):
        self.fn = fn

    def execute(self):
        return self.fn()


class FakeDrive:
    def __init__(self):
        self.files_ = {}          # id -> {name, mimeType, parents}
        self.n = 0

    def files(self):
        return self

    def list(self, q, **_):
        name = re.search(r"name = '(.*?)' and", q).group(1).replace("\\'", "'")
        parent = re.search(r"'([^']+)' in parents", q).group(1)
        mime = re.search(r"mimeType = '([^']+)'", q).group(1)
        hits = [{"id": i, "name": f["name"]} for i, f in self.files_.items()
                if f["name"] == name and parent in f["parents"] and f["mimeType"] == mime]
        return Req(lambda: {"files": hits})

    def create(self, body, **_):
        def go():
            self.n += 1
            fid = f"id{self.n}"
            self.files_[fid] = dict(body)
            if body["mimeType"].endswith("spreadsheet"):
                SHEETS.books[fid] = {"Sheet1": []}
            return {"id": fid}
        return Req(go)


class FakeSheets:
    def __init__(self):
        self.books = {}           # id -> {tab: grid}
        self.calls = []

    def spreadsheets(self):
        return self

    def values(self):
        return self

    def get(self, spreadsheetId, range=None, **_):
        if range is None:                                        # spreadsheets().get(fields=...)
            tabs = self.books[spreadsheetId]
            return Req(lambda: {"sheets": [{"properties": {"title": t, "sheetId": i,
                                                          "gridProperties": {"columnCount": 26}}}
                                           for i, t in enumerate(tabs)]})
        tab = range.strip("'")
        return Req(lambda: {"values": [list(r) for r in self.books[spreadsheetId][tab]]})

    def batchUpdate(self, spreadsheetId, body):
        def go():
            book = self.books[spreadsheetId]
            if "requests" in body:
                for r in body["requests"]:
                    if "updateSheetProperties" in r:
                        old = list(book)[r["updateSheetProperties"]["properties"]["sheetId"]]
                        book[r["updateSheetProperties"]["properties"]["title"]] = book.pop(old)
                    if "addSheet" in r:
                        book[r["addSheet"]["properties"]["title"]] = []
            else:
                for d in body["data"]:
                    tab, rng = d["range"].split("!")
                    row = int(re.match(r"A(\d+)", rng).group(1))
                    grid = book[tab.strip("'")]
                    grid[row - 1] = list(d["values"][0])
            return {}
        return Req(go)

    def clear(self, spreadsheetId, range, body):
        def go():
            self.books[spreadsheetId][range.strip("'")] = []
            return {}
        return Req(go)

    def update(self, spreadsheetId, range, valueInputOption, body):
        assert valueInputOption == "RAW"

        def go():
            tab, rng = range.split("!")
            row = int(re.match(r"A(\d+)", rng).group(1))
            grid = self.books[spreadsheetId][tab.strip("'")]
            while len(grid) < row:
                grid.append([])
            grid[row - 1] = list(body["values"][0])
            return {}
        return Req(go)

    def append(self, spreadsheetId, range, valueInputOption, insertDataOption, body):
        assert valueInputOption == "RAW"
        self.calls.append(("append", len(body["values"])))
        return Req(lambda: self.books[spreadsheetId][range.split("!")[0].strip("'")].extend(
            [list(v) for v in body["values"]]) or {})


SHEETS = FakeSheets()


def test_google_sink_end_to_end():
    drive = FakeDrive()
    sink = GoogleSink("ROOT", "", drive=drive, sheets=SHEETS, write_chunk=100)
    drive.files_["ROOT"] = {"name": "HR", "mimeType": "folder", "parents": []}
    rows = [[i, f"{i:04d}", dt.datetime(2026, 12, 1 + i % 20, 9), "in"] for i in range(1, 251)]
    tables = {"dbo.DeviceLogs": (H, rows)}
    spec = TableSpec.from_dict({"source": "dbo.DeviceLogs", "watermark_column": "LogDate",
                                "key_columns": ["DeviceLogId"]})
    state = LoadState("/tmp/_gs_state.json")
    state.data = {"targets": {}, "sources": {}}
    loader = AttendanceLoader(FakeSource(tables), sink, state, ["01 Raw Data", "SQL Server Attendance"],
                              logging.getLogger("t"))
    res = loader.run([spec])
    assert res[0].status == "OK", res[0].error
    # folders created once, by name
    names = sorted(f["name"] for f in drive.files_.values())
    assert names == ["01 Raw Data", "DeviceLogs", "HR", "SQL Server Attendance"]
    sid = next(i for i, f in drive.files_.items() if f["name"] == "DeviceLogs")
    grid = SHEETS.books[sid]["Data"]
    assert len(grid) == 251 and grid[1][1] == "0001"
    assert ("append", 100) in SHEETS.calls                        # chunked appends

    # second process: change one row, add one -> one in-place update, one append, folders reused
    rows[0][3] = "out"
    rows.append([999, "0999", dt.datetime(2026, 12, 25, 9), "in"])
    sink2 = GoogleSink("ROOT", "", drive=drive, sheets=SHEETS)
    loader2 = AttendanceLoader(FakeSource(tables), sink2, state, ["01 Raw Data", "SQL Server Attendance"],
                               logging.getLogger("t"))
    loader2.state.data["sources"]["dbo.devicelogs"]["watermark"] = "2026-11-30 00:00:00"
    r = loader2.run([spec])[0]
    assert (r.inserted, r.updated) == (1, 1), r
    grid = SHEETS.books[sid]["Data"]
    assert len(grid) == 252 and grid[1][3] == "out" and grid[-1][0] == "999"
    assert len(drive.files_) == 4                                 # nothing new created
