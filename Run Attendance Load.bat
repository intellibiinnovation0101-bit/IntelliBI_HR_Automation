@echo off
REM IntelliBI HR Automation - SQL Server attendance -> Google Drive.
REM First run of a table = full load; every run after = incremental. Safe to run any time.
setlocal
cd /d "%~dp0"
REM A scheduled (background) run must never wait for a git sign-in prompt that nobody can answer.
set GIT_TERMINAL_PROMPT=0
for /f "delims=" %%b in ('git rev-parse --abbrev-ref HEAD 2^>nul') do set BRANCH=%%b
if defined BRANCH git pull -q --ff-only origin %BRANCH% 2>nul
".venv\Scripts\python.exe" hr_data_collection\pyAttendanceSqlLoad.py %*
set RC=%ERRORLEVEL%
REM Scheduled runs (--mode auto) also bring the Employee Onboarding Form responses into HRIntel (only empty fields
REM are filled, nobody is created twice; report in output\onboarding). It never changes the result of the load.
if /i "%~2"=="auto" ".venv\Scripts\python.exe" hr_data_collection\pyOnboardingSync.py --apply
if "%~1"=="" pause
exit /b %RC%
