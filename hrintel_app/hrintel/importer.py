"""
Attendance import: the loader's output (Google Sheets, or its --dry-run CSV folder) -> raw_punch -> attendance_day.

Read-only on the source. A punch is identified by device user and time, so a repeated refresh adds nothing.
"""
from __future__ import annotations

import csv
import datetime as dt
import os
from pathlib import Path

from sqlalchemy import func, insert, select

from . import clock
from .attendance import process
from .schema import employee, raw_punch, sync_run


def read_csv(folder: Path) -> list:
    """The loader's --dry-run CSVs, or the "DeviceLogs <year>" sheets downloaded from Google Sheets as CSV
    ("DeviceLogs 2026 - 2026.csv"). A file downloaded twice adds nothing: a punch is stored once."""
    rows, folder = [], Path(os.path.expandvars(os.path.expanduser(str(folder))))
    if not folder.is_dir():
        raise RuntimeError(f"The attendance CSV folder was not found: {folder}")
    for f in sorted(folder.rglob("DeviceLogs*.csv")):
        try:
            with open(f, newline="", encoding="utf-8-sig") as fh:
                rows += list(csv.DictReader(fh))
        except UnicodeDecodeError:
            raise RuntimeError(f"{f.name} was saved again in another program (probably Excel). Download it again from "
                               "Google Sheets (File > Download > Comma-separated values) and do not open it.") from None
    return rows


def read_drive(cfg: dict) -> list:
    """The "DeviceLogs <year>" sheets. Finds folders and files by name and never creates or changes one."""
    from drive_sink import FOLDER_MIME, SHEET_MIME, GoogleSink, Target
    g = cfg.get("google_drive", {})
    sink = GoogleSink(g.get("root_folder_id", ""), os.environ["GOOGLE_SERVICE_ACCOUNT_FILE"], g.get("impersonate") or "")
    parent = sink.root
    for name in list(g.get("raw_folder_path") or []) + ["DeviceLogs"]:
        parent = sink._find(name, parent, FOLDER_MIME)
        if not parent:
            raise RuntimeError(f"Drive folder '{name}' was not found. Run the attendance load first.")
    rows, year = [], clock.now().year
    for y in range(year - 1, year + 1):
        sid = sink._find(f"DeviceLogs {y}", parent, SHEET_MIME)
        if sid:
            grid = sink.read_all(Target(str(y), f"DeviceLogs {y}", sid))
            rows += [dict(zip(grid[0], r)) for r in grid[1:]] if grid else []
    return rows


def drive_problem(e: Exception) -> str:
    """Why the Google sheets could not be read, in words for Integration Status."""
    key = os.environ.get("GOOGLE_SERVICE_ACCOUNT_FILE", "")
    if not key or not Path(key).is_file():
        return "No Google key: save the service account key as credentials\\service_account.json and restart HRIntel."
    t = str(e)
    if "invalid_grant" in t or "Invalid JWT" in t or "account not found" in t.lower():
        return "Google refused the key in credentials\\service_account.json (deleted or disabled). Create a new key and restart HRIntel."
    if "403" in t or "404" in t or "not found" in t.lower():
        return "The Google key works, but the attendance sheets could not be opened: share the DeviceLogs folder with the key's account (Viewer is enough). " + t[:200]
    return "The Google sheets could not be read: " + t[:300]


def store(c, rows: list, mode: str, covered: str = "", note: str = "") -> dict:
    """Insert the punches not seen before and rebuild only the days they touch."""
    started, seen, new, bad, loaded = clock.stamp(), set(), [], 0, covered
    known = {tuple(r) for r in c.execute(select(raw_punch.c.user_id, raw_punch.c.at))}
    for r in rows:
        user, at = str(r.get("UserId") or "").strip(), str(r.get("LogDate") or "").strip()[:19]
        try:
            dt.datetime.strptime(at, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            bad += 1
            continue
        if not user:
            bad += 1
            continue
        loaded = max(loaded, str(r.get("_Loaded At") or ""))
        if (user, at) in known or (user, at) in seen:
            continue
        seen.add((user, at))
        new.append(dict(user_id=user, at=at, device=str(r.get("DeviceId") or ""), source=str(r.get("_Source Table") or mode),
                        source_id=str(r.get("DeviceLogId") or ""), loaded_at=clock.stamp()))
    if new:
        c.execute(insert(raw_punch), new)
    before = c.execute(select(func.max(sync_run.c.coverage)).where(sync_run.c.status == "Completed")).scalar() or ""
    c.execute(insert(sync_run).values(started=started, finished=clock.stamp(), mode=mode, rows_read=len(rows), inserted=len(new),
                                      status="Completed", coverage=loaded,
                                      note="; ".join(filter(None, [note, f"{bad} row(s) without a valid user or time skipped" if bad else ""]))[:500]))
    if not new and loaded <= before:
        return dict(read=len(rows), inserted=0, skipped=bad)
    process(c, None, min([n["at"][:10] for n in new] + [before[:10] or clock.today()]))
    return dict(read=len(rows), inserted=len(new), skipped=bad)


def refresh(engine, cfg: dict, lock) -> dict:
    src = cfg.get("attendance_source", "none")
    if src == "none":
        return dict(read=0, inserted=0, skipped=0, off=True)
    started = clock.stamp()
    try:
        mode, note = ("Google Drive", "") if src == "drive" else ("CSV", "")
        if src == "drive":
            try:
                rows = read_drive(cfg)
            except Exception as e:  # noqa: BLE001 — said in plain words; downloaded CSVs are read instead when a folder is set
                note = drive_problem(e)
                if not cfg.get("csv_folder"):
                    raise RuntimeError(note) from None
                rows, mode = read_csv(cfg["csv_folder"]), "CSV"
                note += " Read the downloaded CSVs instead."
        else:
            rows = read_csv(cfg["csv_folder"])
        with lock, engine.begin() as c:     # a punch already stored from a CSV is not stored again from the sheets
            return store(c, rows, mode, note=note)
    except Exception as e:
        with lock, engine.begin() as c:
            c.execute(insert(sync_run).values(started=started, finished=clock.stamp(), mode=src, status="Failed", note=str(e)[:500]))
        raise
