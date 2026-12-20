"""
IntelliBI HR Automation — helper steps for "Setup HR Automation.bat" (scripts/setup_hr.ps1).

    python scripts\\setup_helper.py save-sql-login      env HR_SQL_USERNAME / HR_SQL_PASSWORD -> credentials/sql_server.json
    python scripts\\setup_helper.py sql-test            connect; prints the databases (exit 1 on failure)
    python scripts\\setup_helper.py choose-db NAME      config/config.local.yaml › sql_server.database
    python scripts\\setup_helper.py find-key            copy the Operations / Sales service_account.json when missing
    python scripts\\setup_helper.py google-check        Drive access + can we create a spreadsheet? (fixes impersonation)

Nothing here prints a password.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import _bootstrap  # noqa: E402,F401

import config_loader  # noqa: E402
import paths  # noqa: E402

OK, FAIL = 0, 1


def save_sql_login() -> int:
    user = os.environ.get("HR_SQL_USERNAME", "sa") or "sa"
    pwd = os.environ.get("HR_SQL_PASSWORD", "")
    if not pwd:
        print("No password given.")
        return FAIL
    f = paths.CREDENTIALS_DIR / "sql_server.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"username": user, "password": pwd}, indent=2), encoding="utf-8")
    print(f"Saved the SQL Server login for '{user}' in {f} (this file never goes to GitHub).")
    return OK


def sql_test() -> int:
    from sql_source import SqlSource
    cfg = dict(config_loader.get("sql_server", {}) or {})
    cfg["database"] = ""        # test the login against the server only (master), never a guessed database
    src = SqlSource(cfg)
    try:
        src.connect()
        info = src.server_info()
        dbs = src.databases()
    except Exception as e:  # noqa: BLE001
        print(f"Could not connect to SQL Server {cfg.get('server')}: {e}")
        return FAIL
    finally:
        src.close()
    print(f"Connected to {info['server']} (SQL Server {info['version']}, {info['edition']}) with driver {info['driver']}.")
    (paths.CACHE_DIR / "sql_databases.json").write_text(json.dumps(dbs), encoding="utf-8")
    for i, d in enumerate(dbs, 1):
        print(f"  [{i}] {d}")
    return OK


def current_db() -> int:
    """Prints the configured database when it exists on the server, else the one to pick automatically
    (a single eTimeTrack / attendance database), else nothing."""
    import re
    dbs_file = paths.CACHE_DIR / "sql_databases.json"
    dbs = json.loads(dbs_file.read_text(encoding="utf-8")) if dbs_file.exists() else []
    cur = str(config_loader.get("sql_server.database", "") or "").strip()
    if cur and cur in dbs:
        print(cur)
        return OK
    hits = [d for d in dbs if re.search(r"etimetrack|attendance|biometric", d, re.I)]
    if len(hits) == 1:
        config_loader.save_local("sql_server.database", hits[0])
        print(hits[0])
    return OK


def choose_db(name: str) -> int:
    config_loader.save_local("sql_server.database", name)
    print(f"Attendance database set to: {name}")
    return OK


def _sibling(*parts) -> Path:
    return paths.PROJECT_ROOT.parent.joinpath(*parts)


def find_key() -> int:
    target = Path(os.environ["GOOGLE_SERVICE_ACCOUNT_FILE"])
    if target.exists():
        print(f"Google key already in place: {target}")
        return OK
    for proj in ("IntelliBI_Opearation_Automation", "IntelliBI_Operations_Automation", "IntelliBI_Sales_Automation"):
        cand = _sibling(proj, "credentials", "service_account.json")
        if cand.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(cand, target)
            print(f"Copied the Google key from {proj}.")
            return OK
    print("No service_account.json found in the Operations or Sales project.")
    return FAIL


def _impersonation_candidates() -> list:
    out = []
    v = str(config_loader.get("google_drive.impersonate", "") or "").strip()
    if v:
        out.append(v)
    # the account OperationsIntel already impersonates (its own config), never hard-coded here
    for proj in ("IntelliBI_Opearation_Automation", "IntelliBI_Operations_Automation"):
        for name in ("config.yaml", "config.example.yaml"):
            f = _sibling(proj, "operations_app", name)
            if f.exists():
                try:
                    import yaml
                    imp = str((yaml.safe_load(f.read_text(encoding="utf-8")) or {}).get("impersonate") or "").strip()
                    if imp and imp not in out:
                        out.append(imp)
                except Exception:  # noqa: BLE001
                    pass
    return out


def _try(impersonate: str) -> str:
    """'' when the service account (as `impersonate`) can create a spreadsheet in the HR folder, else the reason."""
    from drive_sink import GoogleSink, SHEET_MIME
    sink = GoogleSink(str(config_loader.get("google_drive.root_folder_id", "")),
                      os.environ["GOOGLE_SERVICE_ACCOUNT_FILE"], impersonate=impersonate)
    try:
        sink._exec(sink.drive.files().get(fileId=sink.root, fields="id,name", supportsAllDrives=True),
                   "open the HR folder", tries=2)
    except Exception as e:  # noqa: BLE001
        return f"NO_ACCESS: {e}"
    try:
        logs = sink.ensure_folder([str(x) for x in (config_loader.get("google_drive.log_folder_path") or ["06 Logs"])])
        fid = sink._exec(sink.drive.files().create(body={"name": "_HR setup check", "mimeType": SHEET_MIME,
                                                         "parents": [logs]}, fields="id", supportsAllDrives=True),
                         "create a test sheet", tries=2)["id"]
        sink._exec(sink.drive.files().update(fileId=fid, body={"trashed": True}, supportsAllDrives=True),
                   "remove the test sheet", tries=2)
    except Exception as e:  # noqa: BLE001
        return f"NO_CREATE: {e}"
    return ""


def google_check() -> int:
    key = Path(os.environ["GOOGLE_SERVICE_ACCOUNT_FILE"])
    if not key.exists():
        print("NO_KEY")
        return FAIL
    email = json.loads(key.read_text(encoding="utf-8")).get("client_email", "")
    (paths.CACHE_DIR / "service_account_email.txt").write_text(email, encoding="utf-8")
    current = str(config_loader.get("google_drive.impersonate", "") or "")
    reason = _try(current)
    if not reason:
        print(f"Google Drive OK ({'as ' + current if current else 'service account ' + email}).")
        return OK
    print(f"Service account {email}: {reason.split(':')[0]}")
    for cand in _impersonation_candidates():
        if cand == current:
            continue
        r2 = _try(cand)
        if not r2:
            config_loader.save_local("google_drive.impersonate", cand)
            print(f"Google Drive OK when acting as the folder's Google account ({cand}); saved in config.local.yaml.")
            return OK
        print(f"Acting as {cand}: {r2.split(':')[0]}")
    if reason.startswith("NO_CREATE"):
        # the robot can see the folder but cannot own new files (a service account has no Drive storage)
        print("CANNOT_CREATE: the service account can open the folder but Google does not let it create files there.")
        print(f"Detail: {reason[:300]}")
        return 2
    print("SHARE_NEEDED " + email)
    return FAIL


def main(argv) -> int:
    if not argv:
        print(__doc__)
        return FAIL
    cmd, rest = argv[0], argv[1:]
    return {"save-sql-login": lambda: save_sql_login(), "sql-test": lambda: sql_test(),
            "choose-db": lambda: choose_db(rest[0]), "current-db": lambda: current_db(), "find-key": lambda: find_key(),
            "google-check": lambda: google_check()}[cmd]()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
