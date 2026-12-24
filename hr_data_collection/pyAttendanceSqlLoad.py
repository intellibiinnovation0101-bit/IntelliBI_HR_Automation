"""
================================================================================
  IntelliBI HR Automation — Layer 1
  pyAttendanceSqlLoad.py — local SQL Server attendance  ->  Google Drive (Sheets)
  ------------------------------------------------------------------------------
  First run of a table : FULL load (target cleared, every row written).
  Later runs           : INCREMENTAL (rows since the last watermark, upserted).
  Master tables        : "snapshot" mode, rewritten every run.

  Which tables, keys and watermark columns: config/attendance_sources.json
  (run hr_data_collection/pySqlDiscover.py once to see what the database holds).
  Connection + Drive folder: config/config.yaml › sql_server, google_drive.

  Usage (from the project root):
      python hr_data_collection\\pyAttendanceSqlLoad.py                 # auto: full first time, then incremental
      python hr_data_collection\\pyAttendanceSqlLoad.py --mode full     # re-load everything from scratch
      python hr_data_collection\\pyAttendanceSqlLoad.py --dry-run       # write CSVs to output/exports/drive_preview
      python hr_data_collection\\pyAttendanceSqlLoad.py --tables DeviceLogs Employees

  Exit code 0 = every table loaded, 1 = at least one failed (the others still ran).
================================================================================
"""
from __future__ import annotations

import argparse
import datetime as _dt
import os
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import _bootstrap  # noqa: E402,F401

import config_loader  # noqa: E402
import paths  # noqa: E402
from attendance_loader import AttendanceLoader, LoadState, TableResult, load_specs  # noqa: E402
from drive_sink import CsvSink, GoogleSink  # noqa: E402
from load_alerts import Alerter, smtp_sender  # noqa: E402
from logging_utils import get_logger  # noqa: E402
from sql_source import SqlSource  # noqa: E402

SCRIPT = "pyAttendanceSqlLoad"
RUNLOG_HEADER = ["Run ID", "Started", "Finished", "Target", "Source Table", "Mode", "Rows Read", "Inserted",
                 "Updated", "Unchanged", "Watermark From", "Watermark To", "Status", "Error", "Machine"]


STUCK_AFTER_MIN = 60             # a run still "in progress" after this long is reported, not silently skipped


class RunBusy(SystemExit):
    def __init__(self, msg: str, age_seconds: float):
        super().__init__(msg)
        self.age = age_seconds


class RunLock:
    """One run at a time (Task Scheduler retry + a manual run must not overlap)."""

    def __init__(self, path: Path, stale_seconds: int = 6 * 3600):
        self.path, self.stale = path, stale_seconds

    def __enter__(self):
        if self.path.exists() and time.time() - self.path.stat().st_mtime < self.stale:
            raise RunBusy(f"Another {SCRIPT} run is in progress ({self.path}). Delete the file if it is stale.",
                          time.time() - self.path.stat().st_mtime)
        self.path.write_text(str(os.getpid()))
        return self

    def __exit__(self, *exc):
        try:
            self.path.unlink()
        except FileNotFoundError:
            pass


def _cfg(key, default=None):
    return config_loader.get(key, default)


def write_run_log(sink, folder, name, run_id, started, finished, results, log):
    try:
        t = sink.open_target(folder, name, tab="RunLog")
        grid = sink.read_all(t)
        if not grid:
            sink.write_header(t, RUNLOG_HEADER)
        import platform
        machine = os.environ.get("COMPUTERNAME") or platform.node()
        rows = [[run_id, started, finished, r.target, r.source, r.mode, str(r.rows_read), str(r.inserted),
                 str(r.updated), str(r.unchanged), r.wm_from, r.wm_to, r.status, r.error, machine]
                for r in results]
        if rows:
            sink.append(t, rows)
    except Exception as e:  # noqa: BLE001 — the run log never fails the load
        log.warning(f"Run log not written: {e}")


def _alerter(run_id: str):
    """E-mail alerts about a failed or suspicious run (config attendance.alerts). Off: enabled: false."""
    a = _cfg("attendance.alerts", {}) or {}
    if not a.get("enabled", True):
        return None
    import platform
    creds = Path(os.environ.get("HR_MAIL_FILE") or (paths.CREDENTIALS_DIR / "hr_mail.json"))
    mail = dict(_cfg("hrintel", {}) or {})

    def send(subject: str, body: str) -> None:
        if str(a.get("mode", "send")) == "log" or not creds.exists():
            get_logger(SCRIPT).warning(f"ALERT (not e-mailed: {'mode log' if a.get('mode') == 'log' else 'no ' + creds.name}) {subject}\n{body}")
            return
        smtp_sender(mail, str(creds), [str(x) for x in (a.get("to") or [])])(subject, body)
    return Alerter(str(paths.CACHE_DIR / "attendance_load_alerts.json"), send, repeat_hours=float(a.get("repeat_hours", 24)),
                   machine=os.environ.get("COMPUTERNAME") or platform.node())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Load SQL Server attendance tables into the HR Google Drive folder.")
    ap.add_argument("--mode", choices=["auto", "full", "incremental"], default="auto",
                    help="auto (default): full the first time, incremental after; full: reload everything; "
                         "incremental: never fall back to a full load")
    ap.add_argument("--tables", nargs="*", default=None, help="only these targets (names from attendance_sources.json)")
    ap.add_argument("--dry-run", action="store_true", help="write CSVs under output/exports/drive_preview, not Drive")
    args = ap.parse_args(argv)

    log = get_logger(SCRIPT)
    run_id = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
    started = time.strftime("%Y-%m-%d %H:%M:%S")
    log.info(f"===== {SCRIPT} start (run {run_id}, mode {args.mode}{', DRY RUN' if args.dry_run else ''}) =====")

    sources_file = paths.CONFIG_DIR / str(_cfg("attendance.sources_file", "attendance_sources.json"))
    specs = load_specs(str(sources_file))
    if args.tables:
        wanted = {t.lower() for t in args.tables}
        specs = [s for s in specs if s.target.lower() in wanted]
    specs = [s for s in specs if s.enabled]
    if not specs:
        log.error(f"No tables to load. Fill {sources_file.name} (run hr_data_collection/pySqlDiscover.py first).")
        return 1

    folder = [str(x) for x in (_cfg("google_drive.raw_folder_path") or ["01 Raw Data", "SQL Server Attendance"])]
    log_folder = [str(x) for x in (_cfg("google_drive.log_folder_path") or ["06 Logs"])]
    runlog_name = str(_cfg("google_drive.run_log_name", "HR Attendance Load Log"))

    state_path = paths.CACHE_DIR / ("attendance_load_state.dryrun.json" if args.dry_run else "attendance_load_state.json")

    def open_sink():
        """Google Drive (or the local preview). Inside the guarded block: a Drive sign-in problem is reported, not silent."""
        if args.dry_run:
            s = CsvSink(paths.OUTPUT_EXPORTS_DIR / "drive_preview", logger=log)
        else:
            s = GoogleSink(root_folder_id=str(_cfg("google_drive.root_folder_id", "")),
                           service_account_file=os.environ["GOOGLE_SERVICE_ACCOUNT_FILE"],
                           impersonate=str(_cfg("google_drive.impersonate", "") or ""),
                           write_chunk=int(_cfg("google_drive.write_chunk_rows", 5000)), logger=log)
        # the HR Drive layout: created once, found by name afterwards (nothing is ever deleted)
        for f in (_cfg("google_drive.standard_folders") or []):
            s.ensure_folder([str(x) for x in (f if isinstance(f, list) else [f])])
        return s

    src = SqlSource(_cfg("sql_server", {}) or {})
    results, stale, fatal, loader, sink = [], [], "", None, None
    alerter = None if args.dry_run else _alerter(run_id)
    try:
        with RunLock(paths.CACHE_DIR / f"{SCRIPT}.lock"):
            try:
                sink = open_sink()
                src.connect()
                info = src.server_info()
                log.info(f"SQL Server {info['server']} {info['version']} ({info['edition']}), database "
                         f"{info['database']}, driver {info['driver']}")
                loader = AttendanceLoader(src, sink, LoadState(str(state_path)), folder, log,
                                          force_full=args.mode == "full", incremental_only=args.mode == "incremental")
                results = loader.run(specs)
            finally:
                src.close()
    except RunBusy as e:
        # a normal overlap stays quiet (the next time simply skips); one that has lasted an hour is a stuck run
        if alerter and e.age >= STUCK_AFTER_MIN * 60:
            alerter.evaluate(run_id, [f"An earlier load has been 'in progress' for {int(e.age // 60)} minutes and blocks every new run. "
                                      f"Check the PC, then delete cache\\{SCRIPT}.lock if it is stale."], [])
        raise
    except Exception as e:  # noqa: BLE001 - SQL Server or Google not reachable, bad configuration: say so, never end silently
        fatal = f"{type(e).__name__}: {str(e)[:300]}"
        log.error(f"The run could not complete: {fatal}", exc_info=True)
        results = results or [TableResult("(whole run)", "", "error", status="FAILED", error=fatal)]
    if loader is not None and not fatal:
        stale = loader.freshness(specs, results, _dt.date.today())
        for s in stale:
            log.warning(f"[{s['target']}] no new data since {s['newest']} ({s['age_days']} days; the limit is {s['limit']:g})")
            results.append(TableResult(s["target"], "(freshness)", "check", status="WARNING",
                                       error=f"No new data since {s['newest']} ({s['age_days']} days, limit {s['limit']:g}). "
                                             "Is the attendance software still processing?"))

    finished = time.strftime("%Y-%m-%d %H:%M:%S")
    if sink is not None:
        write_run_log(sink, log_folder, runlog_name, run_id, started, finished, results, log)

    failed = [r for r in results if r.status == "FAILED"]
    warned = [r for r in results if r.status == "WARNING"]
    if alerter:
        try:
            what = alerter.evaluate(run_id, [f"{r.target}: {r.error or 'failed'}" for r in failed],
                                    [f"{r.target}: {r.error}" for r in warned])
            log.info(f"alert: {what}")
        except Exception as e:  # noqa: BLE001 - an alert that cannot be sent never changes the load result
            log.error(f"Alert e-mail could not be sent: {e}")
    if not args.dry_run and len(failed) < len(results):
        # HRIntel watches this file and reads the new punches straight after each load (not only every 15 minutes)
        (paths.CACHE_DIR / "attendance_load.done").write_text(finished, encoding="utf-8")
    log.info("----- summary -----")
    for r in results:
        log.info(f"{r.status:6} {r.target:<28} {r.mode:<11} read {r.rows_read:>8}  new {r.inserted:>8}  "
                 f"upd {r.updated:>6}  same {r.unchanged:>8}  {r.source}{('  ' + r.error) if r.error else ''}")
    # machine-readable line for a future run summary e-mail (same idea as Sales/Ops exec_summary)
    log.info(f"SUMMARY tables={len(results)} failed={len(failed)} warnings={len(warned)} rows_read={sum(r.rows_read for r in results)} "
             f"inserted={sum(r.inserted for r in results)} updated={sum(r.updated for r in results)}")
    log.info(f"===== {SCRIPT} end: {'FAILED' if failed else 'OK with warnings' if warned else 'OK'} =====")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
