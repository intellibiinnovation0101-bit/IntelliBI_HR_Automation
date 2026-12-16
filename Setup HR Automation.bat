@echo off
REM ==========================================================================
REM  IntelliBI HR Automation - one-click setup. Double-click this file.
REM  Gets the code from GitHub, installs Python packages, asks once for the
REM  SQL Server sa password, reads the attendance database, checks Google Drive.
REM ==========================================================================
setlocal
cd /d "%~dp0"
set REPO=https://github.com/intellibiinnovation0101-bit/IntelliBI_HR_Automation.git
set BRANCH=feature/attendance-sql-load

where git >nul 2>nul || (
  echo Git not found - installing Git with winget...
  winget install -e --id Git.Git --accept-package-agreements --accept-source-agreements
  set "PATH=%PATH%;C:\Program Files\Git\cmd"
)
if not exist ".git" (
  git init -q
  git remote add origin %REPO%
)
echo Getting the latest code (%BRANCH%)...
git fetch -q origin %BRANCH% || (echo. & echo Could not reach GitHub. Check the internet / GitHub login and try again. & pause & exit /b 1)
git checkout -q -f -B %BRANCH% origin/%BRANCH% || (echo Could not update the code. & pause & exit /b 1)

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\setup_hr.ps1"
