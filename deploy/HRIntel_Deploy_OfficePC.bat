@echo off
REM ==========================================================================
REM  HRIntel_Deploy_OfficePC.bat - Office PC. Installs the newest HRIntel
REM  release published from the Dell, like SalesIntel_Deploy_OfficePC:
REM    [1] Deploy (Enter)  [2] Check only  [3] Roll back  [4] Repair
REM  Lives in deploy\ of the HR Automation folder. The first time, copy it into
REM  the HR Automation folder (or an empty folder) and double-click it.
REM  Unattended: --yes, --check, --rollback, --repair
REM  data\ (the HRIntel database), output\, credentials\ and the settings are
REM  never deleted; hand-edited program files are saved in the backup first.
REM ==========================================================================
setlocal
title IntelliBI HRIntel - Office PC deployment
net session >nul 2>&1
if %errorlevel% equ 0 goto :admin
echo.
echo  This step needs administrator permission. A Windows prompt will appear - click Yes.
powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -ArgumentList '%* ' -Verb RunAs"
exit /b
:admin
set REPO=https://github.com/intellibiinnovation0101-bit/IntelliBI_HR_Automation.git
set BRANCH=claude/project-thread-hnaerm
REM the HR Automation folder: this folder, or its parent when this file is in deploy\
set "HERE=%~dp0."
if not exist "%~dp0.git" if exist "%~dp0..\.git" set "HERE=%~dp0.."
cd /d "%HERE%"

where git >nul 2>nul || (
  echo Git not found - installing Git with winget...
  winget install -e --id Git.Git --accept-package-agreements --accept-source-agreements
  set "PATH=%PATH%;C:\Program Files\Git\cmd"
)
where git >nul 2>nul || (echo Git could not be installed. Install it from https://git-scm.com and run this file again. & pause & exit /b 1)
if not exist ".git" (
  echo First time in this folder: connecting it to GitHub...
  git init -q
)
git remote get-url origin >nul 2>nul || git remote add origin %REPO%
echo Getting the newest release from GitHub (%BRANCH%)...
git fetch -q origin %BRANCH% || (echo. & echo NOT DEPLOYED - could not reach GitHub. Check the internet and the GitHub sign-in. & pause & exit /b 1)

REM the deployment steps come from the release itself
set "T=%TEMP%\hrintel_deploy"
if not exist "%T%" mkdir "%T%"
git show origin/%BRANCH%:deploy/hrintel_office.ps1 > "%T%\hrintel_office.ps1" || (echo NOT DEPLOYED - the release has no deployment steps. & pause & exit /b 1)
git show origin/%BRANCH%:deploy/hrintel_common.ps1 > "%T%\hrintel_common.ps1" || (echo NOT DEPLOYED - the release has no deployment steps. & pause & exit /b 1)

set ARGS=
:args
if "%~1"=="" goto go
if /i "%~1"=="--yes" set ARGS=%ARGS% -Yes
if /i "%~1"=="--check" set ARGS=%ARGS% -Mode check
if /i "%~1"=="--rollback" set ARGS=%ARGS% -Mode rollback
if /i "%~1"=="--repair" set ARGS=%ARGS% -Mode repair
shift
goto args
:go
powershell -NoProfile -ExecutionPolicy Bypass -File "%T%\hrintel_office.ps1" -Root "%CD%" -Branch %BRANCH% %ARGS%
set RC=%ERRORLEVEL%
echo(
pause
exit /b %RC%
