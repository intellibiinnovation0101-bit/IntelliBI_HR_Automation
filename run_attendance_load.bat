@echo off
REM IntelliBI HR Automation - SQL Server attendance -> Google Drive (full first time, then incremental)
cd /d "%~dp0"
".venv\Scripts\python.exe" hr_data_collection\pyAttendanceSqlLoad.py %*
