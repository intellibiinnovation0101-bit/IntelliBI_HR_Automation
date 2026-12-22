@echo off
REM ==========================================================================
REM  Push HRIntel.bat - Dell (development). Saves the code changes in git and
REM  sends them to GitHub, to the HRIntel branch. Private data never goes:
REM  output\, data\, credentials\, config\config.local.yaml are ignored, and
REM  the push stops if a spreadsheet, database or key file would be included.
REM ==========================================================================
setlocal
cd /d "%~dp0"
set BRANCH=claude/project-thread-hnaerm
for /f "delims=" %%b in ('git rev-parse --abbrev-ref HEAD') do set CUR=%%b
if not "%CUR%"=="%BRANCH%" (echo This folder is on branch %CUR%, not %BRANCH%. Nothing was pushed. & pause & exit /b 1)

git add -A
set BAD=
for /f "delims=" %%f in ('git diff --cached --name-only ^| findstr /r /i "^output/ ^data/ ^credentials/ ^temp/ ^logs/ config/config.local.yaml \.xlsx$ \.xls$ \.db$ \.csv$ \.pdf$ \.key$ \.pem$ \.env$"') do (
  if /i not "%%f"=="credentials/sql_server.example.json" (echo   private file: %%f & set BAD=1)
)
if defined BAD (git reset -q & echo These files must not go to GitHub. Nothing was pushed. & pause & exit /b 1)

git diff --cached --quiet && goto push
echo Changes to send:
git diff --cached --stat
set /p OK=Send these changes to GitHub? (Y/N) 
if /i not "%OK%"=="Y" (git reset -q & echo Nothing was pushed. & pause & exit /b 1)
set MSG=
set /p MSG=Short description of the change: 
if "%MSG%"=="" set MSG=HRIntel update
git commit -q -m "%MSG%" || (git reset -q & echo The commit failed. & pause & exit /b 1)

:push
echo Sending to GitHub (%BRANCH%)...
git push -q -u origin %BRANCH% || (echo The push failed. Check the internet and the GitHub sign-in. & pause & exit /b 1)
git log -1 --format="Sent: %%h  %%s"
echo On the office PC, double-click Pull HRIntel.bat to install it.
pause
