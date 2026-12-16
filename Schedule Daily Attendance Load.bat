@echo off
REM IntelliBI HR Automation - schedule the attendance load every day at 10:00 PM. Double-click once.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\setup_schedule.ps1" -At 22:00
pause
