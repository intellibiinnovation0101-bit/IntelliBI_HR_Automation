@echo off
REM IntelliBI HR Automation - SQL Server attendance -> Google Drive.
REM First run of a table = full load; every run after = incremental. Safe to run any time.
setlocal
cd /d "%~dp0"
for /f "delims=" %%b in ('git rev-parse --abbrev-ref HEAD 2^>nul') do set BRANCH=%%b
if defined BRANCH git pull -q --ff-only origin %BRANCH% 2>nul
".venv\Scripts\python.exe" hr_data_collection\pyAttendanceSqlLoad.py %*
set RC=%ERRORLEVEL%
if "%~1"=="" pause
exit /b %RC%
