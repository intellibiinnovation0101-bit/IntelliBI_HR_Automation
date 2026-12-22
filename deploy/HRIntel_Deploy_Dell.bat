@echo off
REM ==========================================================================
REM  HRIntel_Deploy_Dell.bat - Dell (development). Saves the code changes in git and
REM  sends them to GitHub, to the HRIntel branch. Private data never goes:
REM  output\, data\, credentials\, config\config.local.yaml are ignored, and
REM  the push stops if a spreadsheet, database or key file would be included.
REM ==========================================================================
setlocal
cd /d "%~dp0.."
set BRANCH=claude/project-thread-hnaerm
for /f "delims=" %%b in ('git rev-parse --abbrev-ref HEAD') do set CUR=%%b
if not "%CUR%"=="%BRANCH%" (echo This folder is on branch %CUR%, not %BRANCH%. NOT PUBLISHED. Nothing was pushed. & pause & exit /b 1)

git add -A
set BAD=
set LIST=%TEMP%\hrintel_push_files.txt
git diff --cached --name-only > "%LIST%"
findstr /r /i "^output/ ^data/ ^credentials/ ^temp/ ^logs/ config/config.local.yaml \.xls \.db \.csv \.pdf \.key \.pem \.env \.sqlite" "%LIST%" | findstr /v /i /x /c:"credentials/sql_server.example.json" > "%LIST%.bad"
for %%A in ("%LIST%.bad") do if %%~zA gtr 0 set BAD=1
if defined BAD (
  echo These private files must not go to GitHub:
  type "%LIST%.bad"
  git reset -q
  echo NOT PUBLISHED. Nothing was pushed.
  pause & exit /b 1
)

git diff --cached --quiet && goto push
echo Changes to send:
git diff --cached --stat
set /p OK=Send these changes to GitHub? (Y/N) 
if /i not "%OK%"=="Y" (git reset -q & echo NOT PUBLISHED. Nothing was pushed. & pause & exit /b 1)
set MSG=
set /p MSG=Short description of the change: 
if "%MSG%"=="" set MSG=HRIntel update
git commit -q -m "%MSG%" || (git reset -q & echo The commit failed. & pause & exit /b 1)

:push
echo Sending to GitHub (%BRANCH%)...
git push -q -u origin %BRANCH% || (echo The push failed. Check the internet and the GitHub sign-in. & pause & exit /b 1)
git log -1 --format="Sent: %%h  %%s"
echo.
echo PUBLISHED. On the office PC, double-click deploy\HRIntel_Deploy_OfficePC.bat to install it.
pause
