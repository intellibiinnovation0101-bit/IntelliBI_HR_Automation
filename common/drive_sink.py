"""
================================================================================
  IntelliBI HR Automation — Google Drive / Sheets target  (common/drive_sink.py)
  ------------------------------------------------------------------------------
  Where the loaders write. Two implementations with the same interface:

    GoogleSink  — Google Sheets inside the HR Drive folder (the real target).
                  Folders are found by name under their parent and created when
                  missing; spreadsheets likewise. Nothing is ever deleted.
    CsvSink     — local CSV files under output/exports/ (--dry-run / --local):
                  same layout, no Google access needed.

  A "target" is one spreadsheet (one CSV) with one data tab. Row 1 is the
  header; rows are matched by NAME, so a column added later goes at the end
  and never shifts existing data. Values are written RAW (text stays text:
  employee codes like 0012 keep their zeros).
================================================================================
"""
from __future__ import annotations

import csv
import os
import random
import time
from pathlib import Path
from typing import Dict, List, Optional

FOLDER_MIME = "application/vnd.google-apps.folder"
SHEET_MIME = "application/vnd.google-apps.spreadsheet"
SCOPES = ["https://www.googleapis.com/auth/drive", "https://www.googleapis.com/auth/spreadsheets"]
# Domain-wide delegation of the IntelliBI service account is authorised for the Drive scope ONLY (same as every
# impersonating Operations report, see Ops snapshot/gio.py). Asking for any other scope makes the token request fail;
# the Drive scope also authorises the Sheets API.
IMPERSONATE_SCOPES = ["https://www.googleapis.com/auth/drive"]


def col_letter(n: int) -> str:
    """1 -> A, 27 -> AA."""
    s = ""
    while n > 0:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


class Target:
    """Handle of one spreadsheet/CSV: header + data rows (row numbers are 1-based sheet rows)."""

    def __init__(self, key: str, name: str, ref: str, tab: str = "Data"):
        self.key, self.name, self.ref, self.tab = key, name, ref, tab
        self.header: List[str] = []


# ─────────────────────────────────────────────────────────────────────────────
#  Google
# ─────────────────────────────────────────────────────────────────────────────
class GoogleSink:
    def __init__(self, root_folder_id: str, service_account_file: str, impersonate: str = "",
                 write_chunk: int = 5000, logger=None, drive=None, sheets=None):
        if not root_folder_id:
            raise RuntimeError("google_drive.root_folder_id is empty in config/config.yaml")
        self.root = root_folder_id
        self.write_chunk = max(100, int(write_chunk))
        self.log = logger
        self._folder_cache: Dict[tuple, str] = {}
        if drive is None or sheets is None:
            from google.oauth2 import service_account
            from googleapiclient.discovery import build
            if not os.path.exists(service_account_file):
                raise RuntimeError(f"Service-account key not found: {service_account_file}")
            creds = service_account.Credentials.from_service_account_file(
                service_account_file, scopes=IMPERSONATE_SCOPES if impersonate else SCOPES)
            if impersonate:
                creds = creds.with_subject(impersonate)
            drive = build("drive", "v3", credentials=creds, cache_discovery=False)
            sheets = build("sheets", "v4", credentials=creds, cache_discovery=False)
        self.drive, self.sheets = drive, sheets

    # ── retry wrapper: 429 / 5xx / network blips, exponential back-off ──────
    def _exec(self, req, what: str = "Google API call", tries: int = 6):
        delay = 2.0
        for attempt in range(1, tries + 1):
            try:
                return req.execute()
            except Exception as e:  # noqa: BLE001
                status = getattr(getattr(e, "resp", None), "status", None)
                text = str(e)
                if "storageQuotaExceeded" in text or "storage quota" in text.lower():
                    raise RuntimeError(
                        "Google refused to create the file: the service account has no Drive storage. Set "
                        "google_drive.impersonate in config.yaml to the account that owns the HR folder "
                        "(needs domain-wide delegation), or use a Shared Drive.") from e
                retry = status in (429, 500, 502, 503, 504) or status is None and attempt < tries
                if not retry or attempt == tries:
                    raise
                wait = delay + random.uniform(0, 1)
                if self.log:
                    self.log.warning(f"{what} failed ({status or type(e).__name__}); retry {attempt}/{tries - 1} "
                                     f"in {wait:.0f}s")
                time.sleep(wait)
                delay = min(delay * 2, 64)

    # ── folders ─────────────────────────────────────────────────────────────
    def _find(self, name: str, parent: str, mime: str) -> Optional[str]:
        safe = name.replace("\\", "\\\\").replace("'", "\\'")
        q = f"name = '{safe}' and '{parent}' in parents and mimeType = '{mime}' and trashed = false"
        res = self._exec(self.drive.files().list(q=q, fields="files(id,name)", pageSize=10,
                                                 supportsAllDrives=True, includeItemsFromAllDrives=True),
                         f"find {name!r}")
        files = res.get("files", [])
        return files[0]["id"] if files else None

    def ensure_folder(self, path: List[str]) -> str:
        """Folder id of root/path[0]/path[1]/…, creating missing levels."""
        parent = self.root
        for i, name in enumerate(path):
            ck = tuple(path[: i + 1])
            if ck in self._folder_cache:
                parent = self._folder_cache[ck]
                continue
            fid = self._find(name, parent, FOLDER_MIME)
            if not fid:
                fid = self._exec(self.drive.files().create(
                    body={"name": name, "mimeType": FOLDER_MIME, "parents": [parent]},
                    fields="id", supportsAllDrives=True), f"create folder {name!r}")["id"]
                if self.log:
                    self.log.info(f"Created Drive folder: {'/'.join(path[: i + 1])}")
            self._folder_cache[ck] = fid
            parent = fid
        return parent

    # ── spreadsheets ────────────────────────────────────────────────────────
    def open_target(self, folder: List[str], name: str, tab: str = "Data") -> Target:
        fid = self.ensure_folder(folder)
        sid = self._find(name, fid, SHEET_MIME)
        if not sid:
            sid = self._exec(self.drive.files().create(
                body={"name": name, "mimeType": SHEET_MIME, "parents": [fid]},
                fields="id", supportsAllDrives=True), f"create sheet {name!r}")["id"]
            if self.log:
                self.log.info(f"Created spreadsheet: {'/'.join(folder)}/{name}")
        t = Target("/".join(folder + [name]), name, sid, tab)
        self._ensure_tab(t)
        return t

    def _ensure_tab(self, t: Target):
        meta = self._exec(self.sheets.spreadsheets().get(spreadsheetId=t.ref, fields="sheets.properties"),
                          f"read {t.name}")
        props = [s["properties"] for s in meta.get("sheets", [])]
        if any(p["title"] == t.tab for p in props):
            return
        if len(props) == 1 and props[0]["title"] in ("Sheet1", "Sheet 1"):
            req = {"updateSheetProperties": {"properties": {"sheetId": props[0]["sheetId"], "title": t.tab},
                                             "fields": "title"}}
        else:
            req = {"addSheet": {"properties": {"title": t.tab}}}
        self._exec(self.sheets.spreadsheets().batchUpdate(spreadsheetId=t.ref, body={"requests": [req]}),
                   f"add tab {t.tab}")

    def _sheet_props(self, t: Target) -> dict:
        meta = self._exec(self.sheets.spreadsheets().get(spreadsheetId=t.ref, fields="sheets.properties"),
                          f"read {t.name}")
        for s in meta.get("sheets", []):
            if s["properties"]["title"] == t.tab:
                return s["properties"]
        raise RuntimeError(f"Tab {t.tab!r} missing in {t.name}")

    def _ensure_columns(self, t: Target, ncols: int):
        p = self._sheet_props(t)
        have = p.get("gridProperties", {}).get("columnCount", 26)
        if have < ncols:
            self._exec(self.sheets.spreadsheets().batchUpdate(spreadsheetId=t.ref, body={"requests": [
                {"appendDimension": {"sheetId": p["sheetId"], "dimension": "COLUMNS", "length": ncols - have}}]}),
                f"widen {t.name}")

    def read_all(self, t: Target) -> List[List[str]]:
        res = self._exec(self.sheets.spreadsheets().values().get(
            spreadsheetId=t.ref, range=f"'{t.tab}'", valueRenderOption="UNFORMATTED_VALUE",
            dateTimeRenderOption="FORMATTED_STRING"), f"read {t.name}")
        rows = res.get("values", [])
        return [[("" if v is None else str(v)) for v in r] for r in rows]

    def clear_and_write(self, t: Target, header: List[str], rows: List[List[str]]):
        self._exec(self.sheets.spreadsheets().values().clear(spreadsheetId=t.ref, range=f"'{t.tab}'", body={}),
                   f"clear {t.name}")
        self._ensure_columns(t, len(header))
        self._write_block(t, 1, [header])
        t.header = list(header)
        self.append(t, rows)

    def write_header(self, t: Target, header: List[str]):
        self._ensure_columns(t, len(header))
        self._write_block(t, 1, [header])
        t.header = list(header)

    def append(self, t: Target, rows: List[List[str]]):
        for i in range(0, len(rows), self.write_chunk):
            chunk = rows[i: i + self.write_chunk]
            self._exec(self.sheets.spreadsheets().values().append(
                spreadsheetId=t.ref, range=f"'{t.tab}'!A1", valueInputOption="RAW",
                insertDataOption="INSERT_ROWS", body={"values": chunk}), f"append to {t.name}")

    def update_rows(self, t: Target, updates: Dict[int, List[str]]):
        data = [{"range": f"'{t.tab}'!A{r}:{col_letter(len(v))}{r}", "values": [v]}
                for r, v in sorted(updates.items())]
        for i in range(0, len(data), 500):
            self._exec(self.sheets.spreadsheets().values().batchUpdate(
                spreadsheetId=t.ref, body={"valueInputOption": "RAW", "data": data[i: i + 500]}),
                f"update rows in {t.name}")

    def _write_block(self, t: Target, start_row: int, rows: List[List[str]]):
        width = max(len(r) for r in rows)
        rng = f"'{t.tab}'!A{start_row}:{col_letter(width)}{start_row + len(rows) - 1}"
        self._exec(self.sheets.spreadsheets().values().update(
            spreadsheetId=t.ref, range=rng, valueInputOption="RAW", body={"values": rows}), f"write {t.name}")

    def url(self, t: Target) -> str:
        return f"https://docs.google.com/spreadsheets/d/{t.ref}"


# ─────────────────────────────────────────────────────────────────────────────
#  Local CSV (dry run)
# ─────────────────────────────────────────────────────────────────────────────
class CsvSink:
    def __init__(self, base_dir: Path, logger=None):
        self.base = Path(base_dir)
        self.log = logger

    def ensure_folder(self, path: List[str]) -> str:
        p = self.base.joinpath(*path)
        p.mkdir(parents=True, exist_ok=True)
        return str(p)

    def open_target(self, folder: List[str], name: str, tab: str = "Data") -> Target:
        d = Path(self.ensure_folder(folder))
        # the local copy has no tabs: any tab other than the main one gets a file of its own
        return Target("/".join(folder + [name]), name, str(d / (f"{name}.csv" if tab in ("Data", "RunLog") else f"{name} - {tab}.csv")), tab)

    def read_all(self, t: Target) -> List[List[str]]:
        if not os.path.exists(t.ref):
            return []
        with open(t.ref, newline="", encoding="utf-8") as fh:
            return [list(r) for r in csv.reader(fh)]

    def _write(self, t: Target, rows: List[List[str]]):
        with open(t.ref, "w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerows(rows)

    def clear_and_write(self, t: Target, header, rows):
        self._write(t, [list(header)] + [list(r) for r in rows])
        t.header = list(header)

    def write_header(self, t: Target, header):
        data = self.read_all(t)
        data = [list(header)] + data[1:]
        self._write(t, data)
        t.header = list(header)

    def append(self, t: Target, rows):
        with open(t.ref, "a", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerows(rows)

    def update_rows(self, t: Target, updates: Dict[int, List[str]]):
        data = self.read_all(t)
        for r, v in updates.items():
            data[r - 1] = list(v)
        self._write(t, data)

    def url(self, t: Target) -> str:
        return t.ref
