@echo off
REM IntelliBI HR Automation - schedule the attendance load every day at 9:20, 10:20, 11:20 AM, 12:20, 6, 7, 8 and 10 PM. Double-click once.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\setup_schedule.ps1"
pause
