@echo off
REM HRIntel on the office PC: latest code, packages, office network settings, start at sign-in. Double-click; run again to update.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\deploy_hrintel.ps1" %*
pause
