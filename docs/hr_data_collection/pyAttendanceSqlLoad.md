# pyAttendanceSqlLoad.py — SQL Server attendance → Google Drive

**Layer 1 · `hr_data_collection/`** · helper: `pySqlDiscover.py` · engine: `common/attendance_loader.py`

Copies the attendance tables from the local Microsoft SQL Server (2008 R2 on the office machine) into Google
Sheets in the HR Drive folder. The first run of a table is a **full load**; every run after that is
**incremental**. Small master tables can be re-copied in full every run ("snapshot").

## Flow

```
SQL Server (read-only SELECTs)
   │  pyodbc, streamed 5,000 rows at a time
   ▼
common/attendance_loader.py
   │  full load     first run, or --mode full: clear the target, write every row
   │  incremental   rows with watermark >= last watermark − overlap_days;
   │                new key → append, changed row → update in place, same → skip
   │  snapshot      masters: rewrite the target every run
   ▼
Google Drive  (root folder 1gtCQH55bcfSO6PZT0Qshnte1X4np76rO)
   01 Raw Data/SQL Server Attendance/<Target>                  one spreadsheet per table, tab "Data"
   01 Raw Data/SQL Server Attendance/<Target>/<Target> <YYYY>  when partition_by_year is set
   06 Logs/HR Attendance Load Log                              tab "RunLog": one row per table per run
   02 Consolidated · 03 Reports · 04 Exports · 05 Backups      created now, used by later steps
```

Every row gets three columns at the end: `_Source Table`, `_Row Hash` (detects a changed row), `_Loaded At`.
Values are written RAW, so codes such as `0012` keep their leading zeros and dates are `yyyy-mm-dd HH:MM:SS`.
Columns are matched by header name: a column added to the SQL table later is added at the end of the sheet.

## First-time setup

1. `python -m venv .venv` → `.venv\Scripts\activate` → `pip install -r requirements.txt`
2. **Google:** put the service-account key in `credentials/service_account.json`. A service account cannot own
   files in a normal Drive folder, so either set `google_drive.impersonate` in `config/config.yaml` to the account
   that owns the HR folder (domain-wide delegation with the `drive` and `spreadsheets` scopes), or move the folder
   into a Shared Drive and add the service account as Content manager.
3. **SQL Server login:** copy `credentials/sql_server.example.json` to `credentials/sql_server.json`.
   Recommended: a read-only login instead of `sa` (run once in SSMS as `sa`):

   ```sql
   CREATE LOGIN hr_reader WITH PASSWORD = '<strong password>', CHECK_POLICY = ON;
   USE [<attendance database>];
   CREATE USER hr_reader FOR LOGIN hr_reader;
   EXEC sp_addrolemember 'db_datareader', 'hr_reader';
   ```

   Or set `sql_server.auth: windows` to use the Windows account that runs the script (no password stored).
4. **Discover the database:** `python hr_data_collection\pySqlDiscover.py` lists the databases. Put the
   attendance one in `sql_server.database`, run it again: it writes `output/exports/sql_discovery_<db>_<time>.md`
   and `output/exports/attendance_sources.suggested.json`.
5. Review the suggestion and copy the tables you want into `config/attendance_sources.json`.
6. Try it locally: `python hr_data_collection\pyAttendanceSqlLoad.py --dry-run` (CSVs in
   `output/exports/drive_preview/`, nothing sent to Google; its state is kept separately).
7. Real first run (full load): `"Run Attendance Load.bat"`.

## Usage

| Command | Does |
|---|---|
| `pyAttendanceSqlLoad.py` | auto: full load for a target never loaded, incremental otherwise |
| `--mode full` | reload every target from scratch (safe: rewrites, never duplicates) |
| `--mode incremental` | never falls back to a full load (a never-loaded target fails instead) |
| `--tables DeviceLogs Employees` | only these targets |
| `--dry-run` | local CSVs instead of Drive |

Exit code 0 when every table loaded (a `WARNING` is still 0), 1 when any failed (the other tables still run) or when the whole run could not start. Logs: `logs/pyAttendanceSqlLoad.log`.

## attendance_sources.json

| Field | Meaning |
|---|---|
| `source` | `schema.table`, or a wildcard (`dbo.DeviceLogs_*`) — e.g. one table per month; all go to one target |
| `target` | spreadsheet name (default: the table name) |
| `mode` | `incremental` (needs `watermark_column`) or `snapshot` |
| `watermark_column` | date/time column (re-read with `overlap_days`) or a growing integer ID (strictly greater) |
| `key_columns` | identify a row; with none, the whole row is the key (a changed row is then added again) |
| `partition_by_year` | date column: one spreadsheet per year (Google Sheets holds at most 10 million cells) |
| `overlap_days` | how far back each incremental run re-reads, for punches that reach the database late (default 2) |
| `enabled` | `false` skips the table |
| `dedupe_superseded` | when the source re-creates a row under the same key, the older copy in the sheet is moved to tab `Superseded` (with `_Removed At`) and the newest stays; nothing is deleted for good (24-Dec-2026) |
| `reconcile` | after each incremental load, Drive's row count is compared with SQL Server's; fewer rows in Drive = status `WARNING` (24-Dec-2026) |
| `stale_after_days` | `WARNING` when the newest date loaded is older than this many days — the source has stopped delivering (0 = off) |

## Failures, warnings and e-mail alerts (24-Dec-2026)

Statuses in the run log: `OK`, `WARNING` (loaded, but something needs a look), `FAILED`. A run that cannot start at all
(SQL Server unreachable, Google sign-in refused, bad configuration) is written to the run log as one `(whole run)` row
and ends with exit code 1 — before this it ended without a trace.

`config.yaml` → `attendance.alerts`: `enabled`, `mode` (`send` | `log`), `to` (empty = the HR mailbox writes to itself),
`repeat_hours` (24). One e-mail per problem, a reminder only after `repeat_hours` while it stays the same, a new e-mail when
the problem changes, and one "recovered" e-mail after the next clean run (state: `cache/attendance_load_alerts.json`).
Alerts go through the HRIntel mailbox (`credentials/hr_mail.json`); an alert that cannot be sent only writes a line to the log.
A run that is still "in progress" after 60 minutes (lock file) is reported as stuck; a normal overlap stays quiet.

`AttendanceLogs` is matched by (`EmployeeId`, `AttendanceDate`), not by `AttendanceLogId`: eTimeTrack re-creates processed
days with new ids, which used to add every day a second time. The first run after this change moves the old copies
(936 rows on the 24-Dec-2026 data) to the tab `Superseded` of the same spreadsheet.

## State and recovery

- `cache/attendance_load_state.json`: last watermark per source table, when each target was fully loaded.
  Deleting it makes the next run a full load again — always safe.
- `cache/pyAttendanceSqlLoad.lock` stops two runs overlapping (ignored after 6 hours).
- A new monthly table (`DeviceLogs_1_2027`) after the full load is picked up by the wildcard and loaded
  incrementally from its first row.

## Scheduling (Windows Task Scheduler)

Double-click `Schedule Daily Attendance Load.bat` once. It registers the task **IntelliBI HR - Attendance Load**
(`scripts/setup_schedule.ps1`): every day at 09:20, 10:20, 11:20, 12:20, 14:20, 16:20, 18:20, 19:20, 20:20 and 22:20, `Run Attendance Load.bat --mode auto` (pulls the latest code,
then loads incrementally). Runs never overlap (a load still busy makes the next time skip), and a PC that was off catches up with one run when it is back on. Several loads a day add no duplicate rows (rows are updated by their key) and each run re-reads the last days, so later punches update the day. It runs in the
background like the Sales and Operations tasks ("run whether the user is logged on or not"): no cmd window opens and nobody needs to be signed in (the PC must be on). After updating, double-click `Schedule Daily Attendance Load.bat` once more to replace the old task. Other times: `setup_schedule.ps1 -At 09:20,22:00`. Running it again replaces the task (it shows the old one first).

## Tests

`python -m pytest` — full/incremental/upsert, wildcard + yearly partitions, new columns, snapshot, failures,
Google Sheets calls against a fake Drive/Sheets, the entry script in dry-run. No SQL Server or Google needed.

## Change history

| Date | Change |
|---|---|
| 24-Dec-2026 | Hardening after the stale-AttendanceLogs investigation: `AttendanceLogs` keyed by employee + date, superseded copies moved to tab `Superseded`, Drive-vs-SQL row-count check, stale-source warning, whole-run failures logged, e-mail alerts with recovery notice, stuck-lock report, 10 runs a day. Tests: `tests/test_attendance_checks.py`. |
| 16-Dec-2026 | First version: discovery, full + incremental load, Drive folder layout, run log. First full load: 7,419 rows from 32 tables, counts match SQL Server. Daily 22:00 schedule. |
