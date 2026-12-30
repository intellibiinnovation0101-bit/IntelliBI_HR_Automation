@echo off
REM ==========================================================================
REM  HRIntel_Deploy_Dell.bat - Dell. Publishes a new HRIntel release, like
REM  SalesIntel_Deploy_Dell: pre-checks, blocking tests, version, boot test,
REM  your Y/N approval, then commit and push to GitHub.
REM  --check runs the pre-checks and tests only. Private files (output\, data\,
REM  credentials\, spreadsheets, databases, keys) never go to GitHub.
REM ==========================================================================
setlocal
set ARGS=
:args
if "%~1"=="" goto go
if /i "%~1"=="--check" set ARGS=%ARGS% -Check
if /i "%~1"=="--yes" set ARGS=%ARGS% -Yes
if /i "%~1"=="--retest" set ARGS=%ARGS% -Retest
if /i "%~1"=="--serial" set ARGS=%ARGS% -Serial
shift
goto args
:go
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0hrintel_dell.ps1" %ARGS%
set RC=%ERRORLEVEL%
echo(
pause
exit /b %RC%
