# IntelliBI HR Automation

The HR counterpart of IntelliBI Sales and Operations Automation: the same **layered, portable** layout
(`common/paths.py`, `_bootstrap.py`, `config/config.yaml`, `credentials/`, `logs/`), so the folder can be copied
to another machine, configured once and scheduled without editing source paths.

```
Layer 1  hr_data_collection   SQL Server attendance  ->  Google Drive (full first time, then incremental)
Layer 2  (next)               consolidate attendance + employee master
Layer 3  (next)               attendance / leave reports, HRIntel web app
```

## Quick start

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python hr_data_collection\pySqlDiscover.py          REM what is in the attendance database
python hr_data_collection\pyAttendanceSqlLoad.py --dry-run
"Run Attendance Load.bat"                             REM real load into Google Drive
```

Setup, configuration and scheduling: [`docs/hr_data_collection/pyAttendanceSqlLoad.md`](docs/hr_data_collection/pyAttendanceSqlLoad.md).

## HRIntel web application

Double-click **`Start HRIntel Demo.bat`** for sample data or **`Start HRIntel.bat`** for company data.
Guide: [`docs/hrintel_app/run.md`](docs/hrintel_app/run.md).

## Folder structure

```
IntelliBI_HR_Automation/
├── hr_data_collection/   pySqlDiscover.py, pyAttendanceSqlLoad.py
├── hrintel_app/          run.py, hrintel/ (server), web/ (screens)
├── common/               paths, _bootstrap, config_loader, logging_utils,
│                         sql_source (SQL Server, read-only), drive_sink (Drive/Sheets + CSV dry run),
│                         attendance_loader (full / incremental / snapshot engine)
├── config/               config.yaml, attendance_sources.json
├── credentials/          secrets (git-ignored): service_account.json, sql_server.json
├── docs/                 one .md per script
├── tests/                pytest (offline)
├── cache/ logs/ output/ temp/   created automatically, git-ignored
└── requirements.txt  "Run Attendance Load.bat"
```

Docs policy (same as Operations): each script has a matching `.md` in `docs/`; update it in the same change.
