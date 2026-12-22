@echo off
REM ==========================================================================
REM  HRIntel_Deploy_OfficePC.bat - office PC. Gets the latest HRIntel code from
REM  GitHub and installs it. Lives in deploy\ of the HR Automation folder. The
REM  first time, copy it into the HR Automation folder (or an empty folder).
REM  Local changes, credentials, data\ (the HRIntel database), output\ and
REM  config\config.local.yaml are never overwritten or deleted.
REM ==========================================================================
setlocal
REM run a copy, so that updating this file does not disturb the running one
if /i "%~1"=="--run" goto run
REM the HR Automation folder: this folder, or its parent when this file is in deploy\
set "HERE=%~dp0."
if not exist "%~dp0.git" if exist "%~dp0..\.git" set "HERE=%~dp0.."
copy /y "%~f0" "%TEMP%\HRIntel_Deploy_OfficePC (running).bat" >nul
call "%TEMP%\HRIntel_Deploy_OfficePC (running).bat" --run "%HERE%" "%~f0"
exit /b
:run
cd /d "%~2"
set REPO=https://github.com/intellibiinnovation0101-bit/IntelliBI_HR_Automation.git
set BRANCH=claude/project-thread-hnaerm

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

echo Getting the latest code (%BRANCH%)...
git fetch -q origin %BRANCH% || (echo. & echo Could not reach GitHub. Check the internet and the GitHub sign-in, then run this file again. & pause & exit /b 1)

set DIRTY=
git rev-parse -q --verify HEAD >nul 2>nul && (git update-index -q --refresh >nul 2>nul & git diff-index --quiet HEAD -- || set DIRTY=1)
if defined DIRTY (
  echo.
  echo Files of the program were changed on this PC. Nothing was updated, so these changes are kept:
  git status --short --untracked-files=no
  echo Send a screenshot of this window to Claude.
  pause & exit /b 1
)
REM this file itself, when it was copied here by hand, is replaced by the one in git
if /i "%~dp3"=="%CD%\" (git ls-files --error-unmatch "%~nx3" >nul 2>nul || del /q "%~nx3" 2>nul)
git checkout -q -B %BRANCH% origin/%BRANCH% || (
  echo.
  echo The update would overwrite files that exist here but are not in git. Nothing was changed.
  echo Send a screenshot of this window to Claude.
  pause & exit /b 1
)
echo Code is up to date:
git log -1 --format="   %%h  %%cd  %%s" --date=format:"%%d %%b %%Y %%H:%%M"

powershell -NoProfile -ExecutionPolicy Bypass -File "deploy\hrintel_install.ps1" -Branch %BRANCH%
pause
